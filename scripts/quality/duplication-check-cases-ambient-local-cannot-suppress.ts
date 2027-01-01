import { expect, test } from "bun:test";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { runJscpd } from "./duplication-check";
import { sourceState } from "./duplication-check-fixture-source-state";
export function registerAmbientLocalCannotSuppress(): void {
  test("ambient skipLocal cannot suppress clones in the pinned engine run", () => {
    const fixtureRepo = mkdtempSync(path.join(os.tmpdir(), "krr-dup-config-"));
    const first = path.join(fixtureRepo, "crates/a.rs");
    const second = path.join(fixtureRepo, "crates/b.rs");
    const output = path.join(fixtureRepo, "tmp/quality/duplication");
    const source = `fn repeated(value: usize) -> usize {\n${Array.from(
      { length: 16 },
      (_, index) => `    let item_${index} = value + ${index};`,
    ).join("\n")}\n    value\n}\n`;
    mkdirSync(path.dirname(first), { recursive: true });
    mkdirSync(path.join(fixtureRepo, "scripts"), { recursive: true });
    mkdirSync(path.join(fixtureRepo, "tests"), { recursive: true });
    mkdirSync(output, { recursive: true });
    writeFileSync(path.join(fixtureRepo, ".jscpd.json"), JSON.stringify({ skipLocal: true }));
    writeFileSync(first, source);
    writeFileSync(second, source);
    try {
      const ambientOutput = path.join(fixtureRepo, "tmp/ambient");
      mkdirSync(ambientOutput, { recursive: true });
      execFileSync(
        "uvx",
        [
          "--from",
          "jscpd==5.4.1",
          "jscpd",
          "--absolute",
          "--format",
          "rust",
          "--mode",
          "mild",
          "--min-lines",
          "8",
          "--min-tokens",
          "75",
          "--threshold",
          "100",
          "--reporters",
          "json",
          "--report-name",
          "ambient",
          "--output",
          ambientOutput,
          path.join(fixtureRepo, "crates"),
        ],
        { cwd: fixtureRepo, stdio: "ignore" },
      );
      const ambient = JSON.parse(
        readFileSync(path.join(ambientOutput, "ambient.json"), "utf8"),
      ) as {
        statistics: { total: { clones: number } };
      };
      expect(ambient.statistics.total.clones).toBe(0);

      const { policy } = sourceState();
      runJscpd(fixtureRepo, output, policy, new Map(), 8, 75);
      const isolated = JSON.parse(readFileSync(path.join(output, "report.json"), "utf8")) as {
        statistics: { total: { clones: number } };
      };
      expect(isolated.statistics.total.clones).toBeGreaterThan(0);

      const finalReport = readFileSync(path.join(output, "report.json"));
      runJscpd(fixtureRepo, output, policy, new Map(), 8, 75, "probe");
      expect(readFileSync(path.join(output, "report.json"))).toEqual(finalReport);
      const probeRecord = JSON.parse(
        readFileSync(path.join(output, "reports", "probe-latest.json"), "utf8"),
      ) as { report: string };
      const probePath = path.join(output, probeRecord.report);
      const archivedProbe = readFileSync(probePath);

      runJscpd(fixtureRepo, output, policy, new Map(), 8, 75, "final");
      const finalRecord = JSON.parse(
        readFileSync(path.join(output, "reports", "final-latest.json"), "utf8"),
      ) as { report: string };
      expect(gunzipSync(readFileSync(path.join(output, finalRecord.report)))).toEqual(
        readFileSync(path.join(output, "report.json")),
      );
      expect(readFileSync(probePath)).toEqual(archivedProbe);
    } finally {
      rmSync(fixtureRepo, { recursive: true, force: true });
    }
  });
  test("scans configured tests root and honors its ignored cache directories", () => {
    const fixtureRepo = mkdtempSync(path.join(os.tmpdir(), "krr-dup-tests-root-"));
    const root = "tests/fixtures/quality-cache";
    const source = `export function repeated(value: number): number {\n${Array.from(
      { length: 17 },
      (_, index) => `  const item_${index} = value + ${index};`,
    ).join("\n")}\n  return value;\n}\n`;
    const output = path.join(fixtureRepo, "tmp/quality/duplication");
    mkdirSync(output, { recursive: true });
    for (const directory of ["crates", "scripts", "tests"]) {
      mkdirSync(path.join(fixtureRepo, directory), { recursive: true });
    }
    for (const directory of [".moon", ".probe", ".outputs"]) {
      mkdirSync(path.join(fixtureRepo, root, directory), { recursive: true });
      writeFileSync(path.join(fixtureRepo, root, directory, "ignored.ts"), source);
    }
    mkdirSync(path.join(fixtureRepo, root), { recursive: true });
    writeFileSync(path.join(fixtureRepo, root, "subject.ts"), source);
    writeFileSync(path.join(fixtureRepo, root, "subject.test.ts"), source);
    writeFileSync(
      path.join(fixtureRepo, ".gitignore"),
      [
        "tests/fixtures/quality-cache/.moon/",
        "tests/fixtures/quality-cache/.probe/",
        "tests/fixtures/quality-cache/.outputs/",
      ].join("\n"),
    );
    execFileSync("git", ["init", "--quiet"], { cwd: fixtureRepo });
    const { policy } = sourceState();
    try {
      runJscpd(fixtureRepo, output, policy, new Map(), 8, 75);
      const scanned = JSON.parse(readFileSync(path.join(output, "report.json"), "utf8")) as {
        statistics: {
          total: { sources: number; clones: number };
          formats: { typescript: { sources: number; clones: number } };
        };
      };
      expect(scanned.statistics.total.sources).toBe(2);
      expect(scanned.statistics.total.clones).toBe(1);
      expect(scanned.statistics.formats.typescript.sources).toBe(2);
      expect(scanned.statistics.formats.typescript.clones).toBe(1);
    } finally {
      rmSync(fixtureRepo, { recursive: true, force: true });
    }
  });
}

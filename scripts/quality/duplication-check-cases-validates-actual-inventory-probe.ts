import { expect, test } from "bun:test";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { readCurrentReport, runAndValidateInventoryProbe, runJscpd } from "./duplication-check";
import { sourceState } from "./duplication-check-fixture-source-state";
export function registerValidatesActualInventoryProbe(): void {
  test("validates the actual inventory probe instead of an empty latest report", () => {
    const fixtureRepo = mkdtempSync(path.join(os.tmpdir(), "krr-dup-probe-binding-"));
    const first = path.join(fixtureRepo, "crates/first.rs");
    const second = path.join(fixtureRepo, "crates/second.rs");
    const outputRoot = path.join(fixtureRepo, "tmp/quality");
    const fixture = (name: string) => {
      const body = Array.from(
        { length: 400 },
        (_, index) => `    let ${name}_${index} = ${index}usize.wrapping_mul(${index + 7});`,
      ).join("\n");
      return [
        "fn repeated(value: usize) -> usize {",
        "    let result = value + 1;",
        "    result",
        "}",
        "",
        `fn unique_${name}() -> usize {`,
        body,
        `    ${name}_399`,
        "}",
      ].join("\n");
    };
    mkdirSync(path.join(fixtureRepo, "scripts"), { recursive: true });
    mkdirSync(path.join(fixtureRepo, "tests"), { recursive: true });
    mkdirSync(path.dirname(first), { recursive: true });
    mkdirSync(outputRoot, { recursive: true });
    writeFileSync(first, fixture("alpha"));
    writeFileSync(second, fixture("beta"));
    const typescriptSource = [
      "export function repeated(value: number): number {",
      ...Array.from({ length: 14 }, (_, index) => `  const item_${index} = value + ${index};`),
      "  return value;",
      "}",
    ].join("\n");
    const javascriptSource = [
      "export function repeated(value) {",
      ...Array.from({ length: 14 }, (_, index) => `  const item_${index} = value + ${index};`),
      "  return value;",
      "}",
    ].join("\n");
    const pythonSource = [
      "def repeated(value):",
      ...Array.from({ length: 14 }, (_, index) => `    item_${index} = value + ${index}`),
      "    return value",
    ].join("\n");
    const typescriptPaths = ["first.ts", "second.ts"].map((name) =>
      path.join(fixtureRepo, "scripts", name),
    );
    const javascriptPaths = ["first.js", "second.js"].map((name) =>
      path.join(fixtureRepo, "scripts", name),
    );
    const pythonPaths = ["first.py", "second.py"].map((name) =>
      path.join(fixtureRepo, "tests", name),
    );
    for (const file of typescriptPaths) writeFileSync(file, typescriptSource);
    for (const file of javascriptPaths) writeFileSync(file, javascriptSource);
    for (const file of pythonPaths) writeFileSync(file, pythonSource);

    const { policy } = sourceState();
    try {
      const paths = [first, second, ...typescriptPaths, ...javascriptPaths, ...pythonPaths];
      const missingLatestOutput = path.join(outputRoot, "missing-latest");
      const missingLatestProbePath = runAndValidateInventoryProbe(
        fixtureRepo,
        missingLatestOutput,
        policy,
        new Map(),
        paths,
      );
      const missingLatestProbe = JSON.parse(
        gunzipSync(readFileSync(missingLatestProbePath)).toString("utf8"),
      ) as {
        statistics: { total: { clones: number } };
      };
      expect(missingLatestProbe.statistics.total.clones).toBeGreaterThan(0);
      expect(existsSync(path.join(missingLatestOutput, "report.json"))).toBe(false);

      const emptyLatestOutput = path.join(outputRoot, "empty-latest");
      mkdirSync(emptyLatestOutput, { recursive: true });
      const emptyLatestPath = path.join(emptyLatestOutput, "report.json");
      writeFileSync(emptyLatestPath, "");
      const emptyLatestProbePath = runAndValidateInventoryProbe(
        fixtureRepo,
        emptyLatestOutput,
        policy,
        new Map(),
        paths,
      );
      expect(readFileSync(emptyLatestPath, "utf8")).toBe("");
      expect(
        JSON.parse(gunzipSync(readFileSync(emptyLatestProbePath)).toString("utf8")).statistics.total
          .clones,
      ).toBeGreaterThan(0);

      const acceptedLatestOutput = path.join(outputRoot, "accepted-latest");
      const acceptedReportPath = runJscpd(
        fixtureRepo,
        acceptedLatestOutput,
        policy,
        new Map(),
        8,
        75,
        "final",
      );
      const acceptedReport = readCurrentReport(acceptedReportPath) as {
        statistics: { total: { clones: number } };
      };
      expect(acceptedReport.statistics.total.clones).toBeGreaterThan(0);
      const acceptedLatest = readFileSync(path.join(acceptedLatestOutput, "report.json"));
      const actualProbePath = runAndValidateInventoryProbe(
        fixtureRepo,
        acceptedLatestOutput,
        policy,
        new Map(),
        paths,
      );
      const actualProbe = JSON.parse(
        gunzipSync(readFileSync(actualProbePath)).toString("utf8"),
      ) as {
        statistics: { total: { clones: number } };
      };
      expect(actualProbe.statistics.total.clones).toBeGreaterThan(
        acceptedReport.statistics.total.clones,
      );
      expect(readFileSync(path.join(acceptedLatestOutput, "report.json"))).toEqual(acceptedLatest);
      expect(actualProbePath).not.toBe(acceptedReportPath);
    } finally {
      rmSync(fixtureRepo, { recursive: true, force: true });
    }
  });
}

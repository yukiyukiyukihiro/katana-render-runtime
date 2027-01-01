import { expect, test } from "bun:test";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import {
  assertNoUnapprovedClones,
  readCurrentReport,
  runAndValidateInventoryProbe,
  runJscpd,
  sha256,
  validateInventoryReport,
  validateReport,
} from "./duplication-check";
import { sourceState } from "./duplication-check-fixture-source-state";
import { reportSchema } from "./duplication-schema";
import { collectOwnedSourcePaths } from "./owned-source-inventory";
export function registerKeepsShortOwnedSources(): void {
  test("keeps short owned sources in the probe and validates the thresholded final report", () => {
    const fixtureRepo = realpathSync(
      mkdtempSync(path.join(os.tmpdir(), "krr-dup-final-threshold-")),
    );
    const output = path.join(fixtureRepo, "tmp/quality/duplication");
    const longSource = (name: string) =>
      [
        "fn repeated(value: usize) -> usize {",
        ...Array.from({ length: 18 }, (_, index) => `    let item_${index} = value + ${index};`),
        "    value",
        "}",
        ...Array.from({ length: 400 }, (_, index) => `// ${name}_unique_${index}`),
      ].join("\n");
    for (const root of ["crates", "scripts", "tests"]) {
      mkdirSync(path.join(fixtureRepo, root), { recursive: true });
    }
    const shortSource = path.join(fixtureRepo, "crates/short.rs");
    writeFileSync(shortSource, "const SHORT: usize = 1;\n");
    for (const name of ["first", "second"]) {
      writeFileSync(path.join(fixtureRepo, `crates/${name}.rs`), longSource(name));
    }
    for (const [relative, statement, comment] of [
      ["scripts/support.ts", "export const value", "//"],
      ["scripts/support.js", "export const value", "//"],
      ["tests/support.py", "value", "#"],
    ]) {
      if (relative === undefined || statement === undefined || comment === undefined) {
        throw new Error("support source row is incomplete");
      }
      const content = [
        ...Array.from({ length: 30 }, (_, index) => `${statement}_${index} = ${index};`),
        ...Array.from({ length: 400 }, (_, index) => `${comment} support_unique_${index}`),
      ].join("\n");
      writeFileSync(path.join(fixtureRepo, relative), content);
    }
    execFileSync("git", ["init", "--quiet"], { cwd: fixtureRepo });
    const { policy } = sourceState();
    try {
      const paths = collectOwnedSourcePaths(fixtureRepo, policy);
      expect(paths).toHaveLength(6);
      expect(paths).toContain(shortSource);
      const hashes = () => new Map(paths.map((file) => [file, sha256(readFileSync(file))]));
      const before = hashes();
      const probePath = runAndValidateInventoryProbe(fixtureRepo, output, policy, new Map(), paths);
      const probeBytes = readFileSync(probePath);
      const probe = reportSchema.parse(JSON.parse(gunzipSync(probeBytes).toString()));
      expect(probe.statistics.total.sources).toBe(6);
      expect(probe.statistics.formats.rust.sources).toBe(3);
      expect(() => validateInventoryReport(paths.slice(0, 2), probe, policy)).toThrow(
        "source count",
      );

      const finalPath = runJscpd(
        fixtureRepo,
        output,
        policy,
        new Map(),
        policy.minLines,
        policy.minTokens,
        "final",
      );
      const final = reportSchema.parse(readCurrentReport(finalPath));
      expect(final.statistics.total.sources).toBe(5);
      expect(final.statistics.formats.rust.sources).toBe(2);
      expect(final.duplicates.length).toBeGreaterThan(0);
      const unresolved = validateReport(fixtureRepo, paths, before, hashes(), final, policy);
      expect(unresolved).toBe(final.duplicates.length);
      expect(() => assertNoUnapprovedClones(unresolved)).toThrow("unapproved clone");
      expect(readFileSync(probePath)).toEqual(probeBytes);
      expect(readFileSync(path.join(output, "report.json"))).toEqual(
        gunzipSync(readFileSync(finalPath)),
      );
      writeFileSync(shortSource, "const SHORT: usize = 2;\n");
      expect(() => validateReport(fixtureRepo, paths, before, hashes(), final, policy)).toThrow(
        "source changed",
      );
    } finally {
      rmSync(fixtureRepo, { recursive: true, force: true });
    }
  });
}

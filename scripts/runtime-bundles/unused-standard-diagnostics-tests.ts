import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { inspectStandardUnusedRawReport } from "./runtime-unused-check";
import { createBootstrapLint } from "./unused-bootstrap-mutations";
import {
  directory,
  EXTERNAL_FACTS_SETUP_TIMEOUT_MS,
  repositoryRoot,
} from "./unused-source-fixture";
import { standardGateFixture } from "./unused-standard-fixture";

function bootstrapCase(name: string, code: string, valid: boolean) {
  describe(name, () => {
    type BootstrapLint = ReturnType<typeof createBootstrapLint>;
    let lint: BootstrapLint | undefined;
    let raw: ReturnType<BootstrapLint["collect"]> | undefined;
    // 外部のBiome実行を準備に分け、入力の再照合と判定はテスト本体で行う。
    beforeAll(
      () => {
        lint = createBootstrapLint(
          repositoryRoot,
          fs.mkdtempSync(path.join(directory, "assembled-")),
          code,
        );
        raw = lint.collect();
      },
      { timeout: EXTERNAL_FACTS_SETUP_TIMEOUT_MS },
    );
    afterAll(() => lint?.close());
    test("checks the collected report against its original inputs", () => {
      if (!lint || !raw) throw new Error("missing bootstrap Biome run");
      const prepared = lint;
      const run = raw;
      if (valid) expect(prepared.inspect(run)).toBe(run.snapshot);
      else expect(() => prepared.inspect(run)).toThrow("assembled bootstrap Biome check failed");
    });
  });
}

export function unusedStandardDiagnosticsTests(): void {
  const variable = "let state = false;\n";
  bootstrapCase(
    "the assembled bootstrap must pass real Biome with all cross-file assignments",
    `${variable}state = true;\nconsole.log(state);\n`,
    true,
  );
  bootstrapCase(
    "the assembled bootstrap rejects a missing cross-file assignment",
    `${variable}console.log(state);\n`,
    false,
  );
  bootstrapCase(
    "the assembled bootstrap rejects an assignment to a different binding",
    `${variable}let other = false;\nother = true;\nconsole.log(state, other);\n`,
    false,
  );
  for (const kind of [
    "clone execution",
    "missing raw",
    "raw drift",
    "source drift",
    "config drift",
    "script drift",
    "stale context map",
  ] as const)
    test(`standard unused gate rejects ${kind}`, () => {
      assertDriftRejected(kind);
    });

  test("standard raw Biome info severity preserves summary and other diagnostics", () => {
    const report: {
        summary: {
          errors: number;
          warnings: number;
          infos: number;
          changed: number;
          unchanged: number;
          skipped: number;
          diagnosticsNotPrinted: number;
        };
        diagnostics: {
          severity: "error" | "warning" | "info";
          category: string;
          message: string;
        }[];
      } = {
        summary: {
          errors: 1,
          warnings: 1,
          infos: 1,
          changed: 0,
          unchanged: 3,
          skipped: 0,
          diagnosticsNotPrinted: 0,
        },
        diagnostics: [
          { severity: "error", category: "format", message: "format error" },
          {
            severity: "warning",
            category: "lint/correctness/noUnusedVariables",
            message: "unused",
          },
          { severity: "info", category: "lint/style/useTemplate", message: "style information" },
        ],
      },
      inspected = inspectStandardUnusedRawReport(report, 1, 3);
    expect(inspected.diagnostics).toEqual(report.diagnostics);

    const countMismatch = { ...report, summary: { ...report.summary, infos: 0 } };
    expect(() => inspectStandardUnusedRawReport(countMismatch, 1, 3)).toThrow();

    const unknownSeverity = {
      ...report,
      diagnostics: report.diagnostics.map((diagnostic, index) =>
        index === 2 ? { ...diagnostic, severity: "notice" } : diagnostic,
      ),
    };
    expect(() => inspectStandardUnusedRawReport(unknownSeverity, 1, 3)).toThrow();
  });
}

function assertDriftRejected(kind: string): void {
  const item = standardGateFixture(),
    run = item.collect();
  if (kind === "clone execution")
    expect(() => item.inspect({ ...run })).toThrow("missing/changed actual");
  else {
    if (kind === "missing raw") fs.renameSync(run.reportPath, `${run.reportPath}.old`);
    if (kind === "raw drift") fs.appendFileSync(run.reportPath, " ");
    if (kind === "source drift")
      fs.appendFileSync(path.join(item.root, item.names[0] ?? ""), "// drift\n");
    if (kind === "config drift") fs.appendFileSync(path.join(item.root, "biome.json"), " ");
    if (kind === "script drift")
      fs.writeFileSync(
        path.join(item.root, "package.json"),
        JSON.stringify({ scripts: { biome: "biome check" } }),
      );
    if (kind === "stale context map") {
      Object.assign(item.context.origin.provenance, {
        assemblyMap: "{}",
        normalizationMap: "{}",
      });
      const result = item.inspect(run);
      expect(result.lintAccepted).toBe(false);
      return;
    }
    expect(() => item.inspect(run)).toThrow();
  }
}

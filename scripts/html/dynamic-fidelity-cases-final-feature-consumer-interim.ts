import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { runDynamicFidelity } from "./dynamic-fidelity";
import {
  assertFeatureResultReportsComplete,
  type FeatureCaseResult,
  loadFeatureCatalog,
} from "./feature-catalog";
export function registerFinalFeatureConsumerInterim(): void {
  test("accepts only immutable final and interim thresholds before browser capture", async () => {
    await expect(runDynamicFidelity("", "", 90)).rejects.toThrow(/final.*99/);
    await expect(runDynamicFidelity("", "", 99, { phase: "interim" })).rejects.toThrow(
      /interim.*90/,
    );
    await expect(
      runDynamicFidelity("", "", 90, { phase: "unrecognized" } as never),
    ).rejects.toThrow(/unsupported.*phase/);
  });
  test("final feature consumer rejects an interim envelope and accepts the final array", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-fidelity-phase-"));
    try {
      const catalog = loadFeatureCatalog();
      const toResult = (entry: (typeof catalog.visualAspects)[number]): FeatureCaseResult => ({
        caseId: entry.id,
        status: "passed",
        features: Object.fromEntries(entry.features.map((feature) => [feature, "passed"])),
      });
      const visualResults = catalog.visualAspects.map(toResult);
      const scriptResults = catalog.scriptCases.map(toResult);
      const visualPath = path.join(directory, "visual-results.json");
      const finalScriptPath = path.join(directory, "final-script-results.json");
      const interimScriptPath = path.join(directory, "interim-script-results.json");
      fs.writeFileSync(visualPath, JSON.stringify(visualResults));
      fs.writeFileSync(finalScriptPath, JSON.stringify(scriptResults));
      fs.writeFileSync(
        interimScriptPath,
        JSON.stringify({ phase: "interim", threshold: 90, results: scriptResults }),
      );

      expect(() =>
        assertFeatureResultReportsComplete(catalog, visualPath, finalScriptPath),
      ).not.toThrow();
      expect(() =>
        assertFeatureResultReportsComplete(catalog, visualPath, interimScriptPath),
      ).toThrow(/invalid feature results/);
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}

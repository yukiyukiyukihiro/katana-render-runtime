import fs from "node:fs";
import path from "node:path";
import {
  captureDynamicStatePair,
  captureKrrState,
  DYNAMIC_VIEWPORTS,
} from "./dynamic-fidelity-capture-krr-state";
import { captureChromeState, type DynamicFidelityResult } from "./dynamic-fidelity-run-states";
import { assertExpectedStateMatches, specForDynamicCase } from "./dynamic-state";
import { type FeatureCaseResult, loadFeatureCatalog, readExpectedState } from "./feature-catalog";
import { type FidelityPhase, fidelityThresholdForPhase } from "./fidelity-phase";
import { compareImages, sha256File } from "./reference-capture";

export { captureKrrCatalogCondition } from "./dynamic-fidelity-capture-krr-catalog-condition";
export {
  captureDynamicStatePair,
  captureKrrState,
  DYNAMIC_VIEWPORTS,
  type DynamicViewport,
  type KrrDynamicCapture,
  readKrrDynamicState,
} from "./dynamic-fidelity-capture-krr-state";
export { readKrrDynamicCapture } from "./dynamic-fidelity-krr-capture";
export { type DynamicFidelityResult, runDynamicStates } from "./dynamic-fidelity-run-states";
export { stableJson } from "./dynamic-fidelity-stable-json";
export async function runDynamicFidelity(
  binary: string,
  outputDirectory: string,
  minScore = 99,
  options: { phase: Exclude<FidelityPhase, "final"> } | undefined = undefined,
): Promise<DynamicFidelityResult[]> {
  const phase: FidelityPhase = options?.phase ?? "final";
  const threshold = fidelityThresholdForPhase(phase, minScore);
  const binarySha256 = sha256File(binary);
  fs.mkdirSync(outputDirectory, { recursive: true });
  const { chromium } = await import("playwright");
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage();
  const results: DynamicFidelityResult[] = [];
  try {
    for (const entry of loadFeatureCatalog().scriptCases) {
      for (const viewport of DYNAMIC_VIEWPORTS) {
        const label = `${entry.id}-${viewport.width}x${viewport.height}`;
        const fixture = path.resolve("tests/fixtures/html", entry.fixture);
        const chromePath = path.join(outputDirectory, `${label}-chrome.png`);
        const krrJson = path.join(outputDirectory, `${label}-krr.json`);
        const krrPath = krrJson.replace(/\.json$/, ".png");
        const { sourceSha256, chromeState, krrState } = await captureDynamicStatePair(
          fixture,
          () => captureChromeState(page, entry, chromePath, viewport),
          (expectedSha) =>
            captureKrrState(
              binary,
              fixture,
              specForDynamicCase(entry.id).expression,
              krrJson,
              entry.id,
              viewport,
              expectedSha,
            ),
        );
        assertExpectedStateMatches(readExpectedState(fixture, entry.expectedStateId), chromeState);
        assertExpectedStateMatches(chromeState, krrState);
        const score = compareImages(chromePath, krrPath, threshold);
        results.push({
          caseId: entry.id,
          sourceSha256,
          viewport,
          score,
          passed: score.passed,
          chromePath,
          krrPath,
        });
      }
    }
  } finally {
    await page.close();
    await browser.close();
  }
  if (sha256File(binary) !== binarySha256)
    throw new Error("Dynamic probe binary changed during fidelity capture");
  const fidelityResultPath = path.join(
    outputDirectory,
    phase === "final" ? "fidelity-results.json" : `${phase}-fidelity-results.json`,
  );
  const fidelityResult = phase === "final" ? results : { phase, threshold, results };
  fs.writeFileSync(fidelityResultPath, `${JSON.stringify(fidelityResult, null, 2)}\n`);
  const scriptCases = loadFeatureCatalog().scriptCases;
  const scriptFeatureResults: FeatureCaseResult[] = scriptCases.map((entry) => {
    const caseResults = results.filter((result) => result.caseId === entry.id);
    const passed =
      caseResults.length === DYNAMIC_VIEWPORTS.length &&
      caseResults.every((result) => result.passed);
    return {
      caseId: entry.id,
      status: passed ? "passed" : "failed",
      features: Object.fromEntries(
        entry.features.map((feature) => [feature, passed ? "passed" : "failed"]),
      ),
    };
  });
  const scriptFeatureResultPath = path.join(
    outputDirectory,
    phase === "final" ? "script-feature-results.json" : `${phase}-script-feature-results.json`,
  );
  const scriptFeatureResult =
    phase === "final" ? scriptFeatureResults : { phase, threshold, results: scriptFeatureResults };
  fs.writeFileSync(scriptFeatureResultPath, `${JSON.stringify(scriptFeatureResult, null, 2)}\n`);
  if (
    results.length !== scriptCases.length * DYNAMIC_VIEWPORTS.length ||
    results.some((result) => !result.passed)
  ) {
    throw new Error("Dynamic fidelity score gate failed");
  }
  return results;
}

import fs from "node:fs";
import path from "node:path";
import {
  assertCatalogManifestBinaryProof,
  CATALOG_CAPTURE_SCHEMA,
  type CatalogBinaryProofRef,
  type CatalogCurrentBuild,
} from "./catalog-capture-binary";
import type { CatalogCaptureProducerContext } from "./catalog-capture-producer-context";
import { captureKrrState, DYNAMIC_VIEWPORTS } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { type FidelityPhase, fidelityThresholdForPhase } from "./fidelity-phase";
import { compareImages, sha256File } from "./reference-capture";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite";
import {
  type CatalogStage90ChromeExecutablePin,
  type ChromeFontIdentityCapture,
  INPUT_STATE_FIXTURE,
  INPUT_STATE_OPERATIONS,
  STATE_EXPRESSION,
} from "./visual-state-fidelity-chrome-font-identity-request";
import {
  assertInputStateCatalogCoverage,
  captureChromeState,
  captureReport,
  stableJson,
  type VisualStateResult,
} from "./visual-state-fidelity-specs";
export async function runInputStateFidelity(
  binary: string,
  outputDirectory: string,
  minScore = 99,
  options: { phase: Exclude<FidelityPhase, "final"> } | undefined = undefined,
): Promise<VisualStateResult[]> {
  const phase: FidelityPhase = options?.phase ?? "final";
  const threshold = fidelityThresholdForPhase(phase, minScore);
  assertInputStateCatalogCoverage();
  const binarySha = sha256File(binary);
  const fixtureSha = sha256File(INPUT_STATE_FIXTURE);
  fs.mkdirSync(outputDirectory, { recursive: true });
  const { chromium } = await import("playwright");
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage();
  const results: VisualStateResult[] = [];
  try {
    for (const operation of INPUT_STATE_OPERATIONS) {
      for (const viewport of DYNAMIC_VIEWPORTS) {
        const label = `${operation}-${viewport.width}x${viewport.height}`;
        const chromePath = path.join(outputDirectory, `${label}-chrome.png`);
        const krrJson = path.join(outputDirectory, `${label}-krr.json`);
        const krrState = captureKrrState(
          binary,
          INPUT_STATE_FIXTURE,
          STATE_EXPRESSION,
          krrJson,
          `input-state:${operation}`,
          viewport,
        );
        const report = captureReport(JSON.parse(fs.readFileSync(krrJson, "utf8")) as JsonValue);
        if (report.htmlSha256 !== fixtureSha) {
          throw new Error(`input-state provenance mismatch: ${label}`);
        }
        const chromeState = await captureChromeState(page, operation, viewport, chromePath);
        const stateMatches = stableJson(chromeState) === stableJson(krrState);
        const score = compareImages(chromePath, report.capturePath, threshold);
        results.push({
          operation,
          viewport,
          score,
          stateMatches,
          passed: stateMatches && score.passed,
          chromePath,
          krrPath: report.capturePath,
        });
      }
    }
  } finally {
    await page.close();
    await browser.close();
  }
  if (sha256File(binary) !== binarySha) throw new Error("visual state binary changed");
  if (sha256File(INPUT_STATE_FIXTURE) !== fixtureSha)
    throw new Error("visual state fixture changed");
  const resultPath = path.join(
    outputDirectory,
    phase === "final" ? "fidelity-results.json" : `${phase}-fidelity-results.json`,
  );
  const result = phase === "final" ? results : { phase, threshold, results };
  fs.writeFileSync(resultPath, `${JSON.stringify(result, null, 2)}\n`);
  if (results.length !== INPUT_STATE_OPERATIONS.length * DYNAMIC_VIEWPORTS.length) {
    throw new Error("input-state visual state coverage is incomplete");
  }
  if (results.some((result) => !result.passed))
    throw new Error("input-state visual score gate failed");
  return results;
}
export function assertCatalogCaptureAdmission(
  binary: string,
  binaryProof: CatalogBinaryProofRef,
  currentBuild: CatalogCurrentBuild,
): void {
  assertCatalogManifestBinaryProof({
    schema: CATALOG_CAPTURE_SCHEMA,
    binaryProof,
    currentBuild,
    binaryPath: path.resolve(binary),
    binarySha256: sha256File(binary),
  });
}
export interface CatalogStage90Capture {
  catalogSha256: string;
  binarySha256: string;
  producerContext: CatalogCaptureProducerContext;
  plan: CatalogStage90ConditionPlan;
  conditions: JsonValue[];
  fontIdentityCaptures: ChromeFontIdentityCapture[];
  producerContextAfter: CatalogCaptureProducerContext;
  chromeRuntimeVersion: string;
}
export function selectCatalogDiagnosticConditions(
  fullPlan: CatalogStage90ConditionPlan,
  conditionIds: readonly string[],
): CatalogStage90ConditionPlan {
  if (conditionIds.length === 0 || new Set(conditionIds).size !== conditionIds.length)
    throw new Error("catalog diagnostic conditions must be non-empty and unique");
  const selected = conditionIds.map((conditionId) => {
    const condition = fullPlan.conditions.find((row) => row.conditionId === conditionId);
    if (!condition) throw new Error("catalog diagnostic condition is not in the full plan");
    return condition;
  });
  return { ...fullPlan, conditions: selected };
}
export function resolveCatalogChromeExecutable(pin: CatalogStage90ChromeExecutablePin): {
  path: string;
  sha256: string;
  fontObserver?: true;
} {
  if (
    pin.executablePath.length === 0 ||
    !path.isAbsolute(pin.executablePath) ||
    !/^[a-f0-9]{64}$/.test(pin.executableSha256)
  )
    throw new Error("catalog Chrome executable pin is incomplete");
  const pathValue = fs.realpathSync(pin.executablePath),
    sha256 = sha256File(pathValue);
  if (sha256 !== pin.executableSha256)
    throw new Error("catalog Chrome executable pin does not match the physical file");
  return { path: pathValue, sha256, ...(pin.fontObserver ? { fontObserver: true } : {}) };
}

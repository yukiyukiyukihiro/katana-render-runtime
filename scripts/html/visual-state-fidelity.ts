import fs from "node:fs";
import path from "node:path";
import type { CatalogBinaryProofRef, CatalogCurrentBuild } from "./catalog-capture-binary";
import { catalogStage90RejectionDiagnostics } from "./catalog-stage90-rejection-diagnostics";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogStage90ConditionPlan } from "./stage-score-suite";
import { captureCatalogStage90 } from "./visual-state-fidelity-capture-catalog-stage90with-browser";
import {
  runChromeFontIdentityProbe,
  writeCatalogStage90Observation,
} from "./visual-state-fidelity-catalog-stage90observation";
import {
  type CatalogStage90ChromeExecutablePin,
  type CatalogStage90ResumeOptions,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
import {
  finalizeCatalogFontIdentity,
  finalizeCatalogStage90FontIdentity,
  isCapturedCondition,
} from "./visual-state-fidelity-finalize-catalog-stage90font-identity";
import { jsonArray } from "./visual-state-fidelity-observation-manifest";
import {
  assertCatalogCaptureAdmission,
  selectCatalogDiagnosticConditions,
} from "./visual-state-fidelity-run-input";

export {
  captureChromeCatalogCondition,
  inspectChromeCatalogBoundary,
} from "./visual-state-fidelity-capture-chrome-catalog-condition";
export {
  type ChromeResourceProvenance,
  captureChromePlatformFonts,
} from "./visual-state-fidelity-capture-chrome-platform-fonts";
export { catalogConditionIdentityFields } from "./visual-state-fidelity-catalog-condition-identity-fields";
export {
  type CatalogStage90ChromeExecutablePin,
  type CatalogStage90ResumeOptions,
  type ChromeFontIdentityRequest,
  type ChromeSelectedFont,
  createChromeFontIdentityRequest,
  INPUT_STATE_OPERATIONS,
  type VisualStateSpec,
} from "./visual-state-fidelity-chrome-font-identity-request";
export { ChromeResourceBodyCollector } from "./visual-state-fidelity-chrome-resource-body-collector";
export { copyCatalogStage90Receipt } from "./visual-state-fidelity-copy-catalog-stage90receipt";
export { filterObserverReusableConditions } from "./visual-state-fidelity-filter-observer-reusable-conditions";
export { finalizeCatalogStage90FontIdentity } from "./visual-state-fidelity-finalize-catalog-stage90font-identity";
export {
  chromeFontTextNodeIds,
  jsonResourceFiles,
  jsonSelectedFonts,
} from "./visual-state-fidelity-json-resource-files";
export { runInputStateFidelity } from "./visual-state-fidelity-run-input";
export { VISUAL_STATE_SPECS, type VisualStateResult } from "./visual-state-fidelity-specs";
export async function runCatalogStage90Captures(
  binary: string,
  planPath: string,
  outputDirectory: string,
  resume: CatalogStage90ResumeOptions | undefined,
  chromeExecutable: CatalogStage90ChromeExecutablePin | undefined,
  binaryProof: CatalogBinaryProofRef,
  currentBuild: CatalogCurrentBuild,
): Promise<JsonValue> {
  outputDirectory = path.resolve(outputDirectory);
  assertCatalogCaptureAdmission(binary, binaryProof, currentBuild);
  const capture = await captureCatalogStage90(
    binary,
    planPath,
    outputDirectory,
    resume,
    chromeExecutable,
    undefined,
  );
  const observation = writeCatalogStage90Observation(
    capture,
    binary,
    planPath,
    outputDirectory,
    binaryProof,
    currentBuild,
    "catalog-stage90-captures",
  );
  runChromeFontIdentityProbe(
    binary,
    observation.requestPath,
    observation.responsePath,
    outputDirectory,
  );
  const finalized = finalizeCatalogStage90FontIdentity(
    observation.captureManifestPath,
    path.resolve(planPath),
    observation.responsePath,
    path.join(outputDirectory, "catalog-stage90-captures.json"),
  );
  const finalizedManifest = jsonRecord(finalized, "final catalog stage90 manifest");
  const finalizedConditions = jsonArray(
    finalizedManifest.conditions,
    "final catalog stage90 conditions",
  );
  if (
    observation.conditionsWithRequest.length !== 84 ||
    finalizedConditions.some((condition) => !isCapturedCondition(condition))
  ) {
    console.error(
      JSON.stringify(
        catalogStage90RejectionDiagnostics(
          capture.plan.conditions.map((condition) => condition.conditionId),
          finalizedConditions,
        ),
      ),
    );
    throw new Error("Catalog stage90 capture has unverified conditions; acceptance remains false");
  }
  return finalized;
}
export async function runCatalogStage90DiagnosticCaptures(
  binary: string,
  planPath: string,
  outputDirectory: string,
  diagnosticConditions: readonly string[],
  chromeExecutable: CatalogStage90ChromeExecutablePin,
  binaryProof: CatalogBinaryProofRef,
  currentBuild: CatalogCurrentBuild,
): Promise<JsonValue> {
  outputDirectory = path.resolve(outputDirectory);
  assertCatalogCaptureAdmission(binary, binaryProof, currentBuild);
  const capture = await captureCatalogStage90(
    binary,
    planPath,
    outputDirectory,
    undefined,
    chromeExecutable,
    diagnosticConditions,
  );
  const observation = writeCatalogStage90Observation(
    capture,
    binary,
    planPath,
    outputDirectory,
    binaryProof,
    currentBuild,
    "catalog-stage90-diagnostic-captures",
  );
  runChromeFontIdentityProbe(
    binary,
    observation.requestPath,
    observation.responsePath,
    outputDirectory,
  );
  const finalized = finalizeCatalogStage90DiagnosticFontIdentity(
    observation.captureManifestPath,
    path.resolve(planPath),
    observation.responsePath,
    path.join(outputDirectory, "catalog-stage90-diagnostic-captures.json"),
    diagnosticConditions,
  );
  return finalized;
}
function finalizeCatalogStage90DiagnosticFontIdentity(
  captureManifestPath: string,
  conditionPlanPath: string,
  responsePath: string,
  outputManifestPath: string,
  diagnosticConditions: readonly string[],
): JsonValue {
  const plan = selectCatalogDiagnosticConditions(
    assertCatalogStage90ConditionPlan(
      JSON.parse(fs.readFileSync(conditionPlanPath, "utf8")) as JsonValue,
    ),
    diagnosticConditions,
  );
  return finalizeCatalogFontIdentity(
    captureManifestPath,
    conditionPlanPath,
    responsePath,
    outputManifestPath,
    plan,
    "catalog-stage90-diagnostic-captures",
  );
}

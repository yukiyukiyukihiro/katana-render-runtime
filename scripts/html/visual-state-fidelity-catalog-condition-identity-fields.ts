import fs from "node:fs";
import path from "node:path";
import type { captureKrrCatalogCondition } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite";
import type { captureChromeCatalogCondition } from "./visual-state-fidelity-capture-chrome-catalog-condition";
import type {
  ChromeFontReadiness,
  ChromeResourceProvenance,
} from "./visual-state-fidelity-capture-chrome-platform-fonts";
import { fontObservationJson } from "./visual-state-fidelity-json-resource-files";
export function unknownCatalogCondition(
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  fixtureSha: string,
  binarySha256: string,
  chrome: Awaited<ReturnType<typeof captureChromeCatalogCondition>>,
  chromePath: string,
  reportPath: string,
  chromeReceiptPath: string,
  krr: Extract<ReturnType<typeof captureKrrCatalogCondition>, { status: "unknown" }>,
): JsonValue {
  return {
    ...catalogConditionIdentityFields(tuple, fixtureSha, binarySha256),
    ...chromeConditionEvidence(chrome, tuple.viewport, chromePath, chromeReceiptPath),
    krrReportPath: reportPath,
    krrReportSha256: sha256File(reportPath),
    ...(krr.capturePath ? { krrCapturePath: krr.capturePath } : {}),
    ...(krr.captureSha256 ? { krrCaptureSha256: krr.captureSha256 } : {}),
    ...(krr.stateValue === undefined ? {} : { krrState: krr.stateValue }),
    status: "unverified",
    unknownReason: krr.unknownReason,
    fontIdentityFailureStage: "krr-observation-unknown",
  } as unknown as JsonValue;
}
function chromeConditionEvidence(
  chrome: Awaited<ReturnType<typeof captureChromeCatalogCondition>>,
  viewport: CatalogStage90ConditionPlan["conditions"][number]["viewport"],
  chromePath: string,
  chromeReceiptPath: string,
): Record<string, JsonValue> {
  return {
    viewport: { ...viewport },
    chromePath,
    chromeSha256: sha256File(chromePath),
    chromeReceiptPath,
    chromeReceiptSha256: sha256File(chromeReceiptPath),
    chromeState: chrome.state,
    chromeBoundary: chrome.boundary,
    resourceProvenance: chrome.resourceProvenance as unknown as JsonValue,
    fontIdentityObservation: fontObservationJson(chrome.fontIdentityObservation),
    fontReadiness: chrome.fontReadiness,
  };
}
export function writeUnknownChromeReceipt(
  receiptPath: string,
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  sourceSha256: string,
  binarySha256: string,
  chrome: { state: JsonValue; boundary: JsonValue; fontReadiness: ChromeFontReadiness },
  capturePath: string,
  chromeExecutable: { path: string; sha256: string },
  resourceProvenance: ChromeResourceProvenance,
  traceBinding?: JsonValue,
): void {
  const receipt = {
    schema: "krr-html84-chrome-condition-v1",
    status: "unknown",
    conditionId: tuple.conditionId,
    caseId: tuple.caseId,
    boundaryState: tuple.state,
    operationKind: tuple.operationKind,
    sourceSha256,
    binarySha256,
    viewport: { ...tuple.viewport },
    browserExecutablePath: chromeExecutable.path,
    browserExecutableSha256: chromeExecutable.sha256,
    unknownReason: resourceProvenance.inventoryComplete
      ? "Chrome adapter has no independent physical selected-face/file-byte binding"
      : "Chrome adapter has unknown selected-face identity and incomplete resource body observation",
    capturePath: path.resolve(capturePath),
    captureSha256: sha256File(capturePath),
    state: chrome.state,
    boundary: chrome.boundary,
    fontReadiness: chrome.fontReadiness,
    resourceProvenance,
    fontProvenance: [],
    ...(traceBinding === undefined ? {} : { traceBinding }),
  };
  fs.writeFileSync(receiptPath, `${JSON.stringify(receipt, null, 2)}\n`);
}
export function unverifiedChromeCatalogCondition(
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  sourceSha256: string,
  binarySha256: string,
  chrome: Awaited<ReturnType<typeof captureChromeCatalogCondition>>,
  chromePath: string,
  reportPath: string,
  chromeReceiptPath: string,
  krr: Extract<ReturnType<typeof captureKrrCatalogCondition>, { status: "observed" }>,
): JsonValue {
  return {
    ...catalogConditionIdentityFields(tuple, sourceSha256, binarySha256),
    ...chromeConditionEvidence(chrome, tuple.viewport, chromePath, chromeReceiptPath),
    krrReportPath: reportPath,
    krrReportSha256: sha256File(reportPath),
    krrCapturePath: krr.capturePath,
    krrCaptureSha256: krr.captureSha256,
    krrState: krr.stateValue,
    operationEvidence: krr.operationEvidence as unknown as JsonValue,
    unknownReason:
      "Independent Chrome raw receipt has unknown physical font/browser binary provenance",
    status: "unverified",
  } as unknown as JsonValue;
}
export function catalogConditionIdentityFields(
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  sourceSha256: string,
  binarySha256: string,
): Record<string, JsonValue> {
  return {
    conditionId: tuple.conditionId,
    caseId: tuple.caseId,
    state: tuple.state,
    operationKind: tuple.operationKind,
    ...(tuple.targetSelector ? { targetSelector: tuple.targetSelector } : {}),
    sourceSha256,
    binarySha256,
  };
}

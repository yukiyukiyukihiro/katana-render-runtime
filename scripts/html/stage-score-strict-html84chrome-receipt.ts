import fs from "node:fs";
import { readChromiumFontBinding } from "./chromium-font-binding";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import {
  type Html84ConditionIdentity,
  type StageImageKind,
  type StageViewport,
  strictText,
} from "./stage-score-html84condition-identity";
import {
  assertOnlyStrictKeys,
  assertStrictReceiptFontProvenance,
  assertStrictReceiptResourceProvenance,
  sameViewport,
  strictJsonValue,
  strictPath,
  strictRecord,
} from "./stage-score-strict-html84krr-receipt";
export function assertStrictHtml84ChromeReceipt(
  receiptPathValue: string,
  receiptSha256: string,
  expected: Html84ConditionIdentity,
): { capturePath: string; captureSha256: string; state: JsonValue } {
  const receiptPath = strictPath(receiptPathValue, "independent Chrome raw receipt");
  if (sha256File(receiptPath) !== receiptSha256) throw new Error("Chrome raw receipt SHA differs");
  const receipt = strictRecord(
    JSON.parse(fs.readFileSync(receiptPath, "utf8")),
    "Chrome raw receipt",
  );
  assertOnlyStrictKeys(
    receipt,
    [
      "schema",
      "status",
      "conditionId",
      "caseId",
      "boundaryState",
      "operationKind",
      "sourceSha256",
      "binarySha256",
      "viewport",
      "browserExecutablePath",
      "browserExecutableSha256",
      "capturePath",
      "captureSha256",
      "fontReadiness",
      "state",
      "boundary",
      "resourceProvenance",
      "fontProvenance",
      "traceBinding",
      "unknownReason",
    ],
    "Chrome raw receipt",
  );
  if (
    receipt.schema !== "krr-html84-chrome-condition-v1" ||
    receipt.status !== "observed" ||
    receipt.conditionId !== expected.conditionId ||
    receipt.caseId !== expected.caseId ||
    receipt.boundaryState !== expected.state ||
    receipt.operationKind !== expected.operationKind ||
    receipt.sourceSha256 !== expected.sourceSha256 ||
    receipt.binarySha256 !== expected.binarySha256 ||
    !sameViewport(receipt.viewport, expected.viewport as unknown as JsonValue)
  )
    throw new Error(`Independent Chrome raw receipt identity differs: ${expected.conditionId}`);
  const fontReadiness = strictRecord(receipt.fontReadiness, "Chrome font readiness");
  assertOnlyStrictKeys(fontReadiness, ["status"], "Chrome font readiness");
  if (fontReadiness.status !== "loaded") throw new Error("Chrome fonts are not ready");
  const browserPath = strictPath(
    strictText(receipt.browserExecutablePath, "Chrome executable"),
    "Chrome executable",
  );
  if (
    sha256File(browserPath) !== strictText(receipt.browserExecutableSha256, "Chrome executable SHA")
  )
    throw new Error("Chrome executable byte SHA differs");
  assertStrictReceiptResourceProvenance(receipt.resourceProvenance);
  assertStrictReceiptFontProvenance(receipt.fontProvenance);
  const capturePath = strictPath(
    strictText(receipt.capturePath, "Chrome capture PNG"),
    "Chrome capture PNG",
  );
  const captureSha256 = strictText(receipt.captureSha256, "Chrome capture SHA");
  if (sha256File(capturePath) !== captureSha256) throw new Error("Chrome capture PNG SHA differs");
  if (receipt.traceBinding !== undefined)
    readChromiumFontBinding(receipt.traceBinding, {
      conditionId: expected.conditionId,
      sourceSha256: expected.sourceSha256,
      viewport: expected.viewport,
      browserExecutablePath: browserPath,
      browserExecutableSha256: strictText(receipt.browserExecutableSha256, "Chrome executable SHA"),
      capturePath,
      captureSha256,
    });
  return {
    capturePath,
    captureSha256,
    state: strictJsonValue(receipt.state, "Chrome actual state"),
  };
}
export interface TrustedImageExpectation {
  key: string;
  caseId: string;
  viewport: StageViewport;
  state: string;
  kind: StageImageKind;
  actualScrollY: number;
  maxScrollY: number;
  viewportHeight: number;
  sourceSha256: string;
  referenceSha256: string;
  expectedState?: JsonValue;
}
export interface PerformancePhase {
  name: string;
  observedMs: number;
  baselineMs: number;
  observedMemoryBytes: number;
  baselineMemoryBytes: number;
  measurementPairs: number;
}
export interface TrustedPerformance {
  environment: string;
  conditionId: string;
  phases: PerformancePhase[];
}
export interface TrustedStage90Expectations {
  profile: "stage90";
  threshold: 90;
  sourceSha256: string;
  binarySha256: string;
  images: TrustedImageExpectation[];
  tocKeys: string[];
  performance: TrustedPerformance;
}
export interface StageImageResult extends TrustedImageExpectation {
  rmseScore: number;
  maeScore: number;
  binarySha256: string;
  targetVisible: boolean;
  operationState: "matched";
  evidenceId: string;
  observedState?: JsonValue;
}

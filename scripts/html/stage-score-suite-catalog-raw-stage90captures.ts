import path from "node:path";
import type { CatalogCaptureProducerContext } from "./catalog-capture-producer-context";
import { stableJson } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { ImageComparisonSession } from "./image-comparison-session";
import {
  assertStrictHtml84ChromeReceipt,
  assertStrictHtml84KrrReceipt,
  type Html84ConditionIdentity,
  STAGE90_THRESHOLD,
} from "./stage-score";
import {
  assertCatalogStage90ConditionPlan,
  assertRawCaptureManifest,
  assertRawCaptureTuple,
  records,
  sha,
  text,
} from "./stage-score-suite-catalog-capture-identity";
import {
  type CatalogRawStage90Result,
  type CatalogStage90ConditionPlan,
  record,
} from "./stage-score-suite-catalog-stage90condition-plan";
export function validateCatalogRawStage90Captures(
  manifestValue: JsonValue,
  planValue: JsonValue,
  planPathValue: string,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): CatalogRawStage90Result[] {
  const manifest = record(manifestValue, "catalog stage90 capture manifest");
  const plan = assertCatalogStage90ConditionPlan(planValue, catalogPath);
  assertRawCaptureManifest(manifest, plan, planPathValue);
  const captures = records(manifest.conditions, "catalog raw captures");
  const byId = new Map(
    captures.map((capture) => [text(capture.conditionId, "capture condition id"), capture]),
  );
  if (captures.length !== plan.conditions.length || byId.size !== captures.length)
    throw new Error("catalog raw capture coverage is incomplete or duplicated");
  const nonces = new Set<string>();
  const comparisonSession = new ImageComparisonSession();
  return plan.conditions.map((condition) => {
    const capture = byId.get(condition.conditionId);
    if (!capture) throw new Error(`catalog raw capture is missing: ${condition.conditionId}`);
    return validateRawCaptureCondition(condition, capture, manifest, nonces, comparisonSession);
  });
}
export function validateRawCaptureCondition(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  capture: { [key: string]: JsonValue },
  manifest: { [key: string]: JsonValue },
  nonces: Set<string>,
  comparisonSession: ImageComparisonSession,
): CatalogRawStage90Result {
  assertRawCaptureTuple(condition, capture, manifest);
  const identity = rawCaptureIdentity(condition, manifest);
  const krr = assertStrictHtml84KrrReceipt(
    text(capture.krrReportPath, "KRR raw report path"),
    sha(text(capture.krrReportSha256, "KRR raw report SHA")),
    identity,
  );
  if (nonces.has(krr.executionNonce))
    throw new Error(`reused KRR execution nonce: ${condition.conditionId}`);
  nonces.add(krr.executionNonce);
  const chromeReceiptPath = text(capture.chromeReceiptPath, "Chrome receipt path");
  const chromeReceiptSha256 = sha(text(capture.chromeReceiptSha256, "Chrome receipt SHA"));
  const chrome = assertStrictHtml84ChromeReceipt(chromeReceiptPath, chromeReceiptSha256, identity);
  if (stableJson(krr.state) !== stableJson(chrome.state))
    throw new Error(`independent raw semantic state differs: ${condition.conditionId}`);
  assertCaptureBindings(capture, krr, chrome, condition.conditionId);
  const score = compareRawImagePair(chrome, krr, comparisonSession);
  if (!score.passed)
    throw new Error(`independent raw image score is below 90: ${condition.conditionId}`);
  return {
    conditionId: condition.conditionId,
    krrCapturePath: krr.capturePath,
    krrCaptureSha256: krr.captureSha256,
    chromeCapturePath: chrome.capturePath,
    chromeCaptureSha256: chrome.captureSha256,
    chromeReceiptPath: path.resolve(chromeReceiptPath),
    chromeReceiptSha256,
    score: score.score,
    rmseScore: score.rmseScore,
    maeScore: score.maeScore,
    state: chrome.state,
  };
}
function compareRawImagePair(
  chrome: ReturnType<typeof assertStrictHtml84ChromeReceipt>,
  krr: ReturnType<typeof assertStrictHtml84KrrReceipt>,
  comparisonSession: ImageComparisonSession,
) {
  return comparisonSession.compare(chrome.capturePath, krr.capturePath, STAGE90_THRESHOLD);
}
function rawCaptureIdentity(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  manifest: { [key: string]: JsonValue },
): Html84ConditionIdentity {
  return {
    conditionId: condition.conditionId,
    caseId: condition.caseId,
    state: condition.state,
    operationKind: condition.operationKind,
    ...(condition.targetSelector ? { targetSelector: condition.targetSelector } : {}),
    viewport: condition.viewport,
    sourceSha256: condition.sourceSha256,
    binarySha256: sha(text(manifest.binarySha256, "capture binary SHA")),
  };
}
function assertCaptureBindings(
  capture: { [key: string]: JsonValue },
  krr: ReturnType<typeof assertStrictHtml84KrrReceipt>,
  chrome: ReturnType<typeof assertStrictHtml84ChromeReceipt>,
  conditionId: string,
): void {
  if (
    path.resolve(text(capture.krrCapturePath, "KRR capture path")) !== krr.capturePath ||
    sha(text(capture.krrCaptureSha256, "KRR capture SHA")) !== krr.captureSha256 ||
    path.resolve(text(capture.chromeCapturePath, "Chrome capture path")) !== chrome.capturePath ||
    sha(text(capture.chromeCaptureSha256, "Chrome capture SHA")) !== chrome.captureSha256 ||
    stableJson(capture.chromeState as JsonValue) !== stableJson(chrome.state)
  )
    throw new Error(`catalog raw capture receipt binding differs: ${conditionId}`);
}
export function assertReusableFontEnvironment(
  value: CatalogCaptureProducerContext,
  label: string,
): void {
  if (!value.fontEnvironment?.cacheable)
    throw new Error(`${label} font environment is unavailable for cache reuse`);
}

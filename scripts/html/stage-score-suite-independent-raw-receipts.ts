import fs from "node:fs";
import path from "node:path";
import { stableJson } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import type { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import {
  assertStrictHtml84ChromeReceipt,
  assertStrictHtml84KrrReceipt,
  assertStrictStage90Manifest,
  type Html84ConditionIdentity,
} from "./stage-score";
import { records, sameViewport } from "./stage-score-suite-catalog-capture-identity";
import {
  record,
  type StageScoreSuiteCondition,
  type TrustedSuiteCondition,
} from "./stage-score-suite-catalog-stage90condition-plan";
export function assertConditionSourceAndBinary(
  condition: StageScoreSuiteCondition,
  entry: CatalogCase,
): void {
  const fixture = path.resolve("tests/fixtures/html", entry.fixture);
  if (sha256File(fixture) !== condition.sourceSha256)
    throw new Error(`condition source SHA differs: ${condition.conditionId}`);
  if (!fsFile(condition.binaryPath) || sha256File(condition.binaryPath) !== condition.binarySha256)
    throw new Error(`condition binary differs: ${condition.conditionId}`);
}
export function assertTrustedConditionIdentity(
  condition: StageScoreSuiteCondition,
  trustedCondition: TrustedSuiteCondition,
): void {
  if (
    trustedCondition.caseId !== condition.caseId ||
    trustedCondition.state !== condition.state ||
    trustedCondition.viewport.width !== condition.viewport.width ||
    trustedCondition.viewport.height !== condition.viewport.height ||
    trustedCondition.viewport.scale !== condition.viewport.scale ||
    trustedCondition.sourceSha256 !== condition.sourceSha256 ||
    trustedCondition.binarySha256 !== condition.binarySha256
  )
    throw new Error(`trusted plan tuple differs: ${condition.conditionId}`);
  if (
    trustedCondition.operationKind !== condition.operationKind ||
    trustedCondition.targetSelector !== condition.targetSelector
  )
    throw new Error(`trusted operation identity differs: ${condition.conditionId}`);
}
export function assertStageManifests(
  condition: StageScoreSuiteCondition,
  trustedCondition: TrustedSuiteCondition,
  trusted: { [key: string]: JsonValue },
  candidate: { [key: string]: JsonValue },
  comparisonSession: ImageComparisonSession,
): void {
  if (
    trusted.sourceSha256 !== condition.sourceSha256 ||
    trusted.binarySha256 !== condition.binarySha256
  )
    throw new Error(`trusted provenance differs: ${condition.conditionId}`);
  if (
    candidate.sourceSha256 !== condition.sourceSha256 ||
    candidate.binarySha256 !== condition.binarySha256
  )
    throw new Error(`candidate provenance differs: ${condition.conditionId}`);
  if (candidate.profile !== "stage90" || trusted.profile !== "stage90")
    throw new Error(`condition is not an individual stage90 manifest: ${condition.conditionId}`);
  assertManifestTuple(trusted, condition, "trusted");
  assertManifestTuple(candidate, condition, "candidate");
  assertStrictStage90Manifest(condition.candidate, trustedCondition.trusted, comparisonSession);
}
export function assertIndependentRawReceipts(
  condition: StageScoreSuiteCondition,
  trustedCondition: TrustedSuiteCondition,
  identity: Html84ConditionIdentity,
  executionNonces: Set<string>,
  comparisonSession: ImageComparisonSession,
): void {
  const krr = assertStrictHtml84KrrReceipt(
    condition.rawKrrReportPath,
    condition.rawKrrReportSha256,
    identity,
  );
  if (executionNonces.has(krr.executionNonce))
    throw new Error(`reused KRR execution nonce: ${condition.conditionId}`);
  executionNonces.add(krr.executionNonce);
  const chrome = assertStrictHtml84ChromeReceipt(
    trustedCondition.chromeReceiptPath,
    trustedCondition.chromeReceiptSha256,
    identity,
  );
  if (stableJson(krr.state) !== stableJson(chrome.state))
    throw new Error(`independent raw semantic state differs: ${condition.conditionId}`);
  const candidateManifest = record(condition.candidate, "candidate condition");
  const candidateImages = records(candidateManifest.images, "candidate images");
  if (
    !candidateImages.some((image) => {
      const candidateImage = record(image, "candidate stage image");
      return (
        candidateImage.candidatePath === krr.capturePath &&
        candidateImage.candidateSha256 === krr.captureSha256
      );
    })
  )
    throw new Error(
      `KRR raw capture is not bound to a candidate stage image: ${condition.conditionId}`,
    );
  if (!comparisonSession.compare(krr.capturePath, chrome.capturePath, 90).passed)
    throw new Error(`independent raw image score is below 90: ${condition.conditionId}`);
}
function assertManifestTuple(
  manifest: { [key: string]: JsonValue },
  condition: StageScoreSuiteCondition,
  name: string,
): void {
  const images = records(manifest.images, `${name} images`);
  if (images.length === 0) throw new Error(`${name} images are empty`);
  const performance = record(manifest.performance, `${name} performance`);
  if (performance.conditionId !== condition.conditionId)
    throw new Error(`${name} performance condition differs: ${condition.conditionId}`);
  for (const image of images) {
    if (
      image.caseId !== condition.caseId ||
      image.state !== condition.state ||
      !sameViewport(image.viewport, condition.viewport)
    )
      throw new Error(`${name} image tuple differs: ${condition.conditionId}`);
  }
}
function fsFile(value: string): boolean {
  return path.isAbsolute(value) && requireFile(value);
}
function requireFile(value: string): boolean {
  try {
    return fs.statSync(value).isFile() && !fs.lstatSync(value).isSymbolicLink();
  } catch {
    return false;
  }
}

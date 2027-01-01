import type { JsonValue } from "./dynamic-state";
import { ImageComparisonSession } from "./image-comparison-session";
import {
  STAGE90_THRESHOLD,
  type StageViewport,
  strictText,
} from "./stage-score-html84condition-identity";
import { assertStage90Manifest } from "./stage-score-performance";
import { assertStrictEvidence, assertStrictPng } from "./stage-score-strict-evidence";
import type {
  TrustedImageExpectation,
  TrustedPerformance,
} from "./stage-score-strict-html84chrome-receipt";
import { strictArray, strictPath, strictRecord } from "./stage-score-strict-html84krr-receipt";
/** Strict evidence-bound stage gate. Unlike the diagnostic loader, this recomputes PNG scores. */
export function assertStrictStage90Manifest(
  value: JsonValue,
  trustedValue: JsonValue,
  comparisonSession = new ImageComparisonSession(),
): void {
  assertStage90Manifest(value, trustedValue);
  const manifest = strictRecord(value, "stage manifest");
  const trusted = strictRecord(trustedValue, "trusted stage expectation");
  if (manifest.profile !== "stage90" || manifest.threshold !== STAGE90_THRESHOLD)
    throw new Error("strict stage profile or threshold differs");
  if (
    manifest.sourceSha256 !== trusted.sourceSha256 ||
    manifest.binarySha256 !== trusted.binarySha256
  )
    throw new Error("strict stage provenance differs");
  const actualImages = strictArray(manifest.images, "stage images");
  const trustedImages = strictArray(trusted.images, "trusted images");
  const expected = new Map(trustedImages.map((image) => [strictText(image.key, "key"), image]));
  if (expected.size !== trustedImages.length || actualImages.length !== expected.size)
    throw new Error("strict stage image coverage is incomplete or duplicated");
  const seen = new Set<string>();
  for (const image of actualImages) {
    const key = strictText(image.key, "image key");
    if (seen.has(key)) throw new Error(`duplicate strict stage image: ${key}`);
    seen.add(key);
    const expectation = expected.get(key);
    if (!expectation) throw new Error(`unexpected strict stage image: ${key}`);
    assertStrictImage(
      image,
      expectation,
      strictText(trusted.binarySha256, "binary SHA"),
      comparisonSession,
    );
  }
  if (seen.size !== expected.size) throw new Error("missing strict stage image");
}
function assertStrictImage(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  binarySha256: string,
  comparisonSession: ImageComparisonSession,
): void {
  const referencePath = strictPath(expectation.referencePath, "reference PNG");
  const candidatePath = strictPath(image.candidatePath, "candidate PNG");
  const evidencePath = strictPath(image.operationEvidencePath, "operation evidence");
  const candidateSha = assertStrictPng(
    image,
    expectation,
    referencePath,
    candidatePath,
    binarySha256,
    comparisonSession,
  );
  assertStrictEvidence(image, expectation, evidencePath, candidateSha, binarySha256);
}
export interface AnonymousDocumentExpectations {
  profile: "stage90-anonymous-document";
  sourceSha256: string;
  binarySha256: string;
  images: TrustedImageExpectation[];
  viewports: Array<{
    viewport: StageViewport;
    maxScrollY: number;
    scrollKeys: string[];
    tocKeys: string[];
  }>;
  performance?: TrustedPerformance;
}
export interface AnonymousFidelityFailure {
  kind: "inventory" | "provenance" | "reference" | "score" | "scroll";
  key: string;
  message: string;
}
export interface CanonicalReport {
  htmlPath: string;
  htmlSha256: string;
  viewport: { width: number; height: number; scale: number };
  maxScrollY: number;
  scrollHeight?: number;
  scrolls?: Array<{ name: string; actual: number; capturePath: string }>;
  entries?: Array<{
    destination: string;
    hash: string;
    capturePath: string;
    targetVisible: boolean;
    scrollY: number;
  }>;
}

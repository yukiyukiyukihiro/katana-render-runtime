import fs from "node:fs";
import { assertExpectedStateMatches, type JsonValue } from "./dynamic-state";
import type { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import { STAGE90_THRESHOLD, strictText } from "./stage-score-html84condition-identity";
import { assertReportedScore, assertStrictImageDimensions } from "./stage-score-performance";
import { finite, sameViewport, strictRecord } from "./stage-score-strict-html84krr-receipt";
export function assertStrictPng(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  referencePath: string,
  candidatePath: string,
  binarySha256: string,
  comparisonSession: ImageComparisonSession,
): string {
  const referenceSha = sha256File(referencePath);
  const candidateSha = sha256File(candidatePath);
  if (referenceSha !== strictText(expectation.referenceSha256, "reference SHA"))
    throw new Error(`reference PNG changed: ${strictText(image.key, "image key")}`);
  if (candidateSha !== strictText(image.candidateSha256, "candidate SHA"))
    throw new Error(`candidate PNG SHA differs: ${strictText(image.key, "image key")}`);
  if (candidateSha !== strictText(expectation.candidateSha256, "expected candidate SHA"))
    throw new Error(
      `candidate PNG is not the trusted image: ${strictText(image.key, "image key")}`,
    );
  if (
    strictText(image.sourceSha256, "image source SHA") !==
      strictText(expectation.sourceSha256, "expected source SHA") ||
    strictText(image.binarySha256, "image binary SHA") !== binarySha256
  )
    throw new Error(`strict image provenance differs: ${strictText(image.key, "image key")}`);
  assertStrictImageDimensions(image, expectation, referencePath, candidatePath);
  const score = comparisonSession.compare(referencePath, candidatePath, STAGE90_THRESHOLD);
  if (score.rmseScore < STAGE90_THRESHOLD || score.maeScore < STAGE90_THRESHOLD)
    throw new Error(`strict stage score below 90: ${strictText(image.key, "image key")}`);
  assertReportedScore(image, score.rmseScore, score.maeScore);
  return candidateSha;
}
export function assertStrictEvidence(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  evidencePath: string,
  candidateSha: string,
  binarySha256: string,
): void {
  const evidence = strictRecord(
    JSON.parse(fs.readFileSync(evidencePath, "utf8")),
    "operation evidence",
  );
  if (
    sha256File(evidencePath) !== strictText(image.operationEvidenceSha256, "operation evidence SHA")
  )
    throw new Error(`operation evidence changed: ${strictText(image.key, "image key")}`);
  if (
    evidence.status !== "matched" ||
    evidence.sourceSha256 !== expectation.sourceSha256 ||
    evidence.binarySha256 !== binarySha256 ||
    evidence.candidateSha256 !== candidateSha
  )
    throw new Error(`operation evidence provenance differs: ${strictText(image.key, "image key")}`);
  assertEvidenceTuple(evidence, expectation, strictText(image.key, "image key"));
  assertEvidenceIdentity(evidence, expectation, strictText(image.key, "image key"));
  if (expectation.kind === "state") {
    if (expectation.expectedState === undefined || evidence.observedState === undefined)
      throw new Error(
        `operation evidence state is incomplete: ${strictText(image.key, "image key")}`,
      );
    assertExpectedStateMatches(expectation.expectedState, evidence.observedState);
  }
  if (
    evidence.kind === "scroll" &&
    finite(evidence.requestedY, "requested scroll") !==
      finite(expectation.requestedY, "expected requested scroll")
  )
    throw new Error(
      `operation evidence requested scroll differs: ${strictText(image.key, "image key")}`,
    );
  if (evidence.kind === "toc") {
    if (
      strictText(evidence.destination, "TOC destination") !==
        strictText(expectation.destination, "expected TOC destination") ||
      strictText(evidence.hash, "TOC hash") !== strictText(expectation.hash, "expected TOC hash")
    )
      throw new Error(
        `operation evidence destination differs: ${strictText(image.key, "image key")}`,
      );
  }
}
function assertEvidenceTuple(
  evidence: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  key: string,
): void {
  for (const field of [
    "caseId",
    "state",
    "actualScrollY",
    "maxScrollY",
    "targetVisible",
    "nonce",
  ]) {
    if (
      evidence[field] === undefined ||
      expectation[field] === undefined ||
      evidence[field] !== expectation[field]
    )
      throw new Error(`operation evidence tuple differs: ${key}`);
  }
}
function assertEvidenceIdentity(
  evidence: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  key: string,
): void {
  if (
    evidence.key !== expectation.key ||
    evidence.kind !== expectation.kind ||
    !sameViewport(evidence.viewport, expectation.viewport) ||
    strictText(evidence.observedHash, "observed hash") !==
      strictText(expectation.observedHash, "expected observed hash")
  )
    throw new Error(`operation evidence identity differs: ${key}`);
}

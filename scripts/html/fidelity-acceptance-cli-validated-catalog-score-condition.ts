import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { jsonText } from "./fidelity-acceptance-cli-catalog-font-probe";
import type { validateCatalogRawStage90Captures } from "./stage-score-suite";
export function validatedCatalogScoreCondition(
  capture: { [key: string]: JsonValue },
  score: ReturnType<typeof validateCatalogRawStage90Captures>[number],
): JsonValue {
  if (capture.status !== "captured")
    throw new Error(`catalog capture is not verified: ${score.conditionId}`);
  const capturePath = path.resolve(jsonText(capture.chromeCapturePath, "Chrome capture path"));
  const receiptPath = path.resolve(jsonText(capture.chromeReceiptPath, "Chrome receipt path"));
  if (
    capturePath !== score.chromeCapturePath ||
    jsonText(capture.chromeCaptureSha256, "Chrome capture SHA") !== score.chromeCaptureSha256 ||
    receiptPath !== score.chromeReceiptPath ||
    jsonText(capture.chromeReceiptSha256, "Chrome receipt SHA") !== score.chromeReceiptSha256 ||
    path.resolve(jsonText(capture.krrCapturePath, "KRR capture path")) !== score.krrCapturePath ||
    jsonText(capture.krrCaptureSha256, "KRR capture SHA") !== score.krrCaptureSha256
  )
    throw new Error(`catalog capture score binding differs: ${score.conditionId}`);
  return {
    conditionId: score.conditionId,
    capturePath,
    captureSha256: score.chromeCaptureSha256,
    captureSize: fs.statSync(capturePath).size,
    receiptPath,
    receiptSha256: score.chromeReceiptSha256,
    receiptSize: fs.statSync(receiptPath).size,
    krrCapturePath: score.krrCapturePath,
    krrCaptureSha256: score.krrCaptureSha256,
    krrCaptureSize: fs.statSync(score.krrCapturePath).size,
    score: score.score,
    rmseScore: score.rmseScore,
    maeScore: score.maeScore,
    state: score.state,
  } as unknown as JsonValue;
}
export function rejectAllFontConditions(conditionIds: readonly string[], reason: string) {
  return {
    established: false,
    rejected: conditionIds.map((conditionId) => ({ conditionId, reason })),
  };
}

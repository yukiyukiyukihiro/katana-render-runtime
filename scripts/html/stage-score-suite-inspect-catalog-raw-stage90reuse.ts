import fs from "node:fs";
import {
  assertCatalogProducerContext,
  sameCatalogProducerContext,
} from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import {
  assertCatalogStage90ConditionPlan,
  assertRawCaptureManifest,
  records,
  sha,
  text,
} from "./stage-score-suite-catalog-capture-identity";
import {
  assertReusableFontEnvironment,
  validateRawCaptureCondition,
} from "./stage-score-suite-catalog-raw-stage90captures";
import {
  type CatalogRawStage90ReuseContext,
  type CatalogRawStage90ReuseResult,
  type CatalogStage90ConditionPlan,
  record,
} from "./stage-score-suite-catalog-stage90condition-plan";
/** Diagnostic only: identifies captured conditions safe to re-use for the current run. */
export function inspectCatalogRawStage90Reuse(
  manifestValue: JsonValue,
  planValue: JsonValue,
  context: CatalogRawStage90ReuseContext,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): CatalogRawStage90ReuseResult {
  const plan = assertCatalogStage90ConditionPlan(planValue, catalogPath);
  const planIds = plan.conditions.map((condition) => condition.conditionId);
  const rejectAll = (reason: string): CatalogRawStage90ReuseResult => ({
    reusableConditionIds: [],
    rejected: planIds.map((conditionId) => ({ conditionId, reason })),
  });
  try {
    const manifest = record(manifestValue, "catalog stage90 capture manifest");
    const capturedPlanPath = text(manifest.planPath, "capture plan path");
    assertRawCaptureManifest(manifest, plan, capturedPlanPath);
    const capturedContext = assertCatalogProducerContext(manifest.producerContext);
    assertReusableFontEnvironment(capturedContext, "captured");
    assertReusableFontEnvironment(context.producerContext, "current");
    if (!sameCatalogProducerContext(manifest.producerContext, context.producerContext))
      return rejectAll("capture producer context differs");
    if (
      sha256File(fs.realpathSync(context.planPath)) !==
      sha256File(fs.realpathSync(capturedPlanPath))
    )
      return rejectAll("current plan identity differs");
    assertCurrentBinaryIdentity(manifest, context.binaryPath);
    const currentChromePath = fs.realpathSync(context.chromeExecutablePath);
    const currentChromeSha256 = sha256File(currentChromePath);
    if (currentChromeSha256 !== context.chromeExecutableSha256)
      return rejectAll("current Chrome executable identity differs");
    const capturedChromeRuntimeVersion = text(
      manifest.chromeRuntimeVersion,
      "capture Chrome runtime version",
    );
    if (capturedChromeRuntimeVersion !== context.chromeRuntimeVersion)
      return rejectAll("current Chrome runtime version differs");
    const captures = records(manifest.conditions, "catalog raw captures");
    const byId = new Map(
      captures.map((capture) => [text(capture.conditionId, "capture condition id"), capture]),
    );
    if (captures.length !== plan.conditions.length || byId.size !== captures.length)
      return rejectAll("capture inventory is incomplete or duplicated");
    return inspectRawCaptureConditions(
      plan,
      manifest,
      byId,
      currentChromePath,
      context.chromeExecutableSha256,
    );
  } catch (error) {
    return rejectAll(error instanceof Error ? error.message : String(error));
  }
}
function inspectRawCaptureConditions(
  plan: CatalogStage90ConditionPlan,
  manifest: { [key: string]: JsonValue },
  captures: Map<string, { [key: string]: JsonValue }>,
  currentChromePath: string,
  currentChromeSha256: string,
): CatalogRawStage90ReuseResult {
  const nonces = new Set<string>();
  const comparisonSession = new ImageComparisonSession();
  const reusableConditionIds: string[] = [];
  const rejected: Array<{ conditionId: string; reason: string }> = [];
  for (const condition of plan.conditions) {
    const capture = captures.get(condition.conditionId);
    if (!capture) {
      rejected.push({ conditionId: condition.conditionId, reason: "capture is missing" });
      continue;
    }
    try {
      validateRawCaptureCondition(condition, capture, manifest, nonces, comparisonSession);
      assertCurrentChromeIdentity(capture, currentChromePath, currentChromeSha256);
      reusableConditionIds.push(condition.conditionId);
    } catch (error) {
      rejected.push({
        conditionId: condition.conditionId,
        reason: error instanceof Error ? error.message : String(error),
      });
    }
  }
  return { reusableConditionIds, rejected };
}
function assertCurrentBinaryIdentity(
  manifest: { [key: string]: JsonValue },
  currentBinaryPathValue: string,
): void {
  const manifestPath = fs.realpathSync(text(manifest.binaryPath, "capture binary path"));
  const currentPath = fs.realpathSync(currentBinaryPathValue);
  if (
    manifestPath !== currentPath ||
    sha256File(currentPath) !== sha(text(manifest.binarySha256, "capture binary SHA"))
  )
    throw new Error("current binary identity differs");
}
function assertCurrentChromeIdentity(
  capture: { [key: string]: JsonValue },
  currentChromePath: string,
  currentChromeSha256: string,
): void {
  const receiptPath = text(capture.chromeReceiptPath, "Chrome receipt path");
  const receipt = record(JSON.parse(fs.readFileSync(receiptPath, "utf8")), "Chrome raw receipt");
  const receiptPathValue = fs.realpathSync(
    text(receipt.browserExecutablePath, "Chrome executable"),
  );
  if (
    receiptPathValue !== currentChromePath ||
    text(receipt.browserExecutableSha256, "Chrome executable SHA") !== currentChromeSha256
  )
    throw new Error("current Chrome executable identity differs");
}
export function positive(value: JsonValue | undefined, name: string): number {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0)
    throw new Error(`invalid ${name}`);
  return value;
}

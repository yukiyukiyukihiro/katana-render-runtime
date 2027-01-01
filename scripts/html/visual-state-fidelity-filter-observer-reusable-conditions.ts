import { createHash } from "node:crypto";
import fs from "node:fs";
import type { JsonValue } from "./dynamic-state";
import { assertStrictHtml84ChromeReceipt, type Html84ConditionIdentity } from "./stage-score";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite";
import { jsonRecord } from "./visual-state-fidelity-chrome-font-identity-request";
import { jsonText } from "./visual-state-fidelity-observation-manifest";
import { stableJson } from "./visual-state-fidelity-specs";
export function sha256Bytes(bytes: Buffer): string {
  return createHash("sha256").update(bytes).digest("hex");
}
export function filterObserverReusableConditions(
  plan: CatalogStage90ConditionPlan,
  reusableConditionIds: readonly string[],
  finalizedById: ReadonlyMap<string, JsonValue>,
  observationById: ReadonlyMap<string, JsonValue>,
  context: {
    chromeExecutablePath: string;
    chromeExecutableSha256: string;
  },
): { reusableConditionIds: string[]; rejected: Array<{ conditionId: string; reason: string }> } {
  const reusable: string[] = [];
  const rejected: Array<{ conditionId: string; reason: string }> = [];
  for (const conditionId of reusableConditionIds) {
    try {
      assertObserverReusableCondition(plan, conditionId, finalizedById, observationById, context);
      reusable.push(conditionId);
    } catch (error) {
      rejected.push({
        conditionId,
        reason: error instanceof Error ? error.message : String(error),
      });
    }
  }
  return { reusableConditionIds: reusable, rejected };
}
function assertObserverReusableCondition(
  plan: CatalogStage90ConditionPlan,
  conditionId: string,
  finalizedById: ReadonlyMap<string, JsonValue>,
  observationById: ReadonlyMap<string, JsonValue>,
  context: { chromeExecutablePath: string; chromeExecutableSha256: string },
): void {
  const tuple = plan.conditions.find((condition) => condition.conditionId === conditionId);
  if (!tuple) throw new Error("observer resume condition is absent from the current plan");
  const finalized = jsonRecord(
    finalizedById.get(conditionId),
    "prior finalized condition for observer resume",
  );
  const observation = jsonRecord(
    observationById.get(conditionId),
    "prior observation condition for observer resume",
  );
  const expected: Html84ConditionIdentity = {
    conditionId,
    caseId: jsonText(finalized.caseId, "prior case id"),
    state: jsonText(finalized.state, "prior state"),
    operationKind: jsonText(finalized.operationKind, "prior operation kind"),
    ...(finalized.targetSelector === undefined
      ? {}
      : { targetSelector: jsonText(finalized.targetSelector, "prior target selector") }),
    viewport: tuple.viewport,
    sourceSha256: tuple.sourceSha256,
    binarySha256: jsonText(finalized.binarySha256, "prior binary SHA"),
  };
  const finalizedReceipt = readCatalogResumeReceipt(
    finalized,
    "finalized Chrome receipt for observer resume",
  );
  const observationReceipt = readCatalogResumeReceipt(
    observation,
    "prior Chrome receipt for observer resume",
  );
  if (finalizedReceipt.value.traceBinding === undefined)
    throw new Error("finalized Chrome receipt has no observer trace binding");
  if (observationReceipt.value.traceBinding === undefined)
    throw new Error("prior Chrome receipt has no observer trace binding");
  if (!sameJson(finalizedReceipt.value.traceBinding, observationReceipt.value.traceBinding))
    throw new Error("prior Chrome receipt trace binding differs from finalized receipt");
  assertStrictHtml84ChromeReceipt(finalizedReceipt.path, finalizedReceipt.sha256, expected);
  const receiptValue = finalizedReceipt.value;
  const browserExecutablePath = jsonText(
    receiptValue.browserExecutablePath,
    "prior Chrome executable path for observer resume",
  );
  const browserExecutableSha256 = jsonText(
    receiptValue.browserExecutableSha256,
    "prior Chrome executable SHA for observer resume",
  );
  if (
    browserExecutablePath !== context.chromeExecutablePath ||
    browserExecutableSha256 !== context.chromeExecutableSha256
  )
    throw new Error("prior Chrome receipt executable pin differs from the current browser");
}
function readCatalogResumeReceipt(
  row: Record<string, JsonValue>,
  label: string,
): { path: string; sha256: string; value: Record<string, JsonValue> } {
  const receiptPath = jsonText(row.chromeReceiptPath, `${label} path`);
  const receiptSha256 = jsonText(row.chromeReceiptSha256, `${label} SHA`);
  const receiptBytes = fs.readFileSync(receiptPath);
  if (sha256Bytes(receiptBytes) !== receiptSha256) throw new Error(`${label} SHA differs`);
  return {
    path: receiptPath,
    sha256: receiptSha256,
    value: jsonRecord(JSON.parse(receiptBytes.toString("utf8")) as JsonValue, label),
  };
}
export function sameJson(left: JsonValue, right: JsonValue): boolean {
  return stableJson(left) === stableJson(right);
}

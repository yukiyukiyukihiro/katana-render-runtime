import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogComplete, type CatalogCase, loadFeatureCatalog } from "./feature-catalog";
import { ImageComparisonSession } from "./image-comparison-session";
import { sha256File } from "./reference-capture";
import type { Html84ConditionIdentity } from "./stage-score";
import {
  parseCandidateCondition,
  parseTrustedCondition,
} from "./stage-score-suite-candidate-condition";
import { records, text } from "./stage-score-suite-catalog-capture-identity";
import {
  record,
  type StageScoreSuiteCondition,
  type TrustedSuiteCondition,
} from "./stage-score-suite-catalog-stage90condition-plan";
import {
  assertConditionInventory,
  assertTrustedConditionInventory,
} from "./stage-score-suite-condition-inventory";
import {
  assertConditionSourceAndBinary,
  assertIndependentRawReceipts,
  assertStageManifests,
  assertTrustedConditionIdentity,
} from "./stage-score-suite-independent-raw-receipts";
import { catalogOperationIdentity } from "./stage-score-suite-required-tuples";

export {
  assertCatalogCaptureIdentity,
  assertCatalogStage90ConditionPlan,
} from "./stage-score-suite-catalog-capture-identity";
export { validateCatalogRawStage90Captures } from "./stage-score-suite-catalog-raw-stage90captures";
export type {
  CatalogRawStage90Result,
  CatalogRawStage90ReuseContext,
  CatalogRawStage90ReuseResult,
  CatalogStage90ConditionPlan,
  StageScoreSuiteCondition,
  StageScoreSuiteManifest,
} from "./stage-score-suite-catalog-stage90condition-plan";
export { inspectCatalogRawStage90Reuse } from "./stage-score-suite-inspect-catalog-raw-stage90reuse";
export {
  createCatalogStage90ConditionPlan,
  requiredStageScoreTuples,
} from "./stage-score-suite-required-tuples";
export function assertStageScoreSuite(
  value: JsonValue,
  trustedSuitePlan: JsonValue,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): void {
  const suite = record(value, "stage score suite");
  if (suite.profile !== "stage90-suite" || suite.threshold !== 90 || suite.acceptance !== false)
    throw new Error("invalid stage score suite profile");
  if (path.resolve(text(suite.catalogPath, "catalog path")) !== path.resolve(catalogPath))
    throw new Error("suite catalog path differs");
  if (sha256File(path.resolve(catalogPath)) !== text(suite.catalogSha256, "catalog SHA"))
    throw new Error("suite catalog SHA differs");
  const catalog = loadFeatureCatalog(catalogPath);
  assertCatalogComplete(catalog);
  const conditions = records(suite.conditions, "suite conditions").map(parseCandidateCondition);
  const trustedPlan = record(trustedSuitePlan, "trusted suite plan");
  if (trustedPlan.profile !== "stage90-trusted-plan")
    throw new Error("invalid trusted suite plan profile");
  const trustedConditions = records(trustedPlan.conditions, "trusted plan conditions").map(
    parseTrustedCondition,
  );
  assertConditionInventory(conditions, catalog);
  assertTrustedConditionInventory(trustedConditions, catalog);
  const executionNonces = new Set<string>();
  const comparisonSession = new ImageComparisonSession();
  for (const condition of conditions) {
    const trusted = trustedConditions.find((item) => item.conditionId === condition.conditionId);
    if (!trusted) throw new Error(`missing trusted condition: ${condition.conditionId}`);
    assertCondition(condition, trusted, catalog, executionNonces, comparisonSession);
  }
}
function assertCondition(
  condition: StageScoreSuiteCondition,
  trustedCondition: TrustedSuiteCondition,
  catalog: { scriptCases: CatalogCase[]; visualAspects: CatalogCase[] },
  executionNonces: Set<string>,
  comparisonSession: ImageComparisonSession,
): void {
  const entry = [...catalog.visualAspects, ...catalog.scriptCases].find(
    (item) => item.id === condition.caseId,
  );
  if (!entry) throw new Error(`unrecognized suite case: ${condition.caseId}`);
  const expectedOperation = catalogOperationIdentity(condition.caseId, condition.state);
  if (
    condition.operationKind !== expectedOperation.operationKind ||
    condition.targetSelector !== expectedOperation.targetSelector
  )
    throw new Error(`condition operation differs from catalog: ${condition.conditionId}`);
  assertConditionSourceAndBinary(condition, entry);
  assertTrustedConditionIdentity(condition, trustedCondition);
  const trusted = record(trustedCondition.trusted, "trusted condition");
  const candidate = record(condition.candidate, "candidate condition");
  assertStageManifests(condition, trustedCondition, trusted, candidate, comparisonSession);
  const identity: Html84ConditionIdentity = {
    conditionId: condition.conditionId,
    caseId: condition.caseId,
    state: condition.state,
    operationKind: condition.operationKind,
    ...(condition.targetSelector ? { targetSelector: condition.targetSelector } : {}),
    viewport: condition.viewport,
    sourceSha256: condition.sourceSha256,
    binarySha256: condition.binarySha256,
  };
  assertIndependentRawReceipts(
    condition,
    trustedCondition,
    identity,
    executionNonces,
    comparisonSession,
  );
}

import fs from "node:fs";
import path from "node:path";
import type { chromium } from "playwright";
import { assertCatalogManifestBinaryProof } from "./catalog-capture-binary";
import { sameCatalogProducerContext } from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import {
  assertCatalogStage90ConditionPlan,
  type CatalogStage90ConditionPlan,
} from "./stage-score-suite";
import {
  jsonRecord,
  type ResolvedCatalogChromeExecutable,
} from "./visual-state-fidelity-chrome-font-identity-request";
import { stableJson } from "./visual-state-fidelity-specs";
export function assertLaunchedChromeIdentity(
  server: Awaited<ReturnType<typeof chromium.launchServer>>,
  requestedChrome: ResolvedCatalogChromeExecutable | undefined,
): ResolvedCatalogChromeExecutable {
  const chromeProcess = server.process();
  if (!chromeProcess.spawnfile)
    throw new Error("Chrome server process did not expose its executable path");
  const pathValue = fs.realpathSync(chromeProcess.spawnfile);
  const sha256 = sha256File(pathValue);
  if (requestedChrome && (pathValue !== requestedChrome.path || sha256 !== requestedChrome.sha256))
    throw new Error("launched Chrome executable does not match the requested pin");
  return {
    path: pathValue,
    sha256,
    ...(requestedChrome?.fontObserver ? { fontObserver: true } : {}),
  };
}
export function requireChromeRuntimeVersion(browser: { version(): string }): string {
  const version = browser.version();
  if (!version) throw new Error("Chrome runtime version is empty");
  return version;
}
export interface CatalogStage90ResumeState {
  reusableConditionIds: Set<string>;
  finalizedById: Map<string, JsonValue>;
  observationById: Map<string, JsonValue>;
  rejected?: Array<{ conditionId: string; reason: string }>;
  rejectionReason?: string;
}
export function rejectedPlanIds(
  planPath: string,
  reason: string,
): Array<{ conditionId: string; reason: string }> {
  const plan = assertCatalogStage90ConditionPlan(
    JSON.parse(fs.readFileSync(path.resolve(planPath), "utf8")) as JsonValue,
  );
  return plan.conditions.map((condition) => ({
    conditionId: condition.conditionId,
    reason,
  }));
}
export function assertObservationManifest(
  observation: Record<string, JsonValue>,
  finalized: Record<string, JsonValue>,
  plan: CatalogStage90ConditionPlan,
  planPath: string,
): void {
  assertCatalogManifestBinaryProof(observation);
  assertCatalogManifestBinaryProof(finalized);
  if (
    observation.profile !== "catalog-stage90-captures" ||
    observation.threshold !== 90 ||
    observation.acceptance !== false ||
    observation.catalogPath !== plan.catalogPath ||
    observation.catalogSha256 !== plan.catalogSha256 ||
    path.resolve(jsonText(observation.planPath, "observation plan path")) !==
      path.resolve(planPath) ||
    observation.planSha256 !== sha256File(planPath) ||
    observation.binaryPath !== finalized.binaryPath ||
    observation.binarySha256 !== finalized.binarySha256 ||
    stableJson(observation.binaryProof ?? null) !== stableJson(finalized.binaryProof ?? null) ||
    stableJson(observation.currentBuild ?? null) !== stableJson(finalized.currentBuild ?? null) ||
    observation.chromeRuntimeVersion !== finalized.chromeRuntimeVersion
  )
    throw new Error("prior catalog observation identity differs");
  if (
    !sameCatalogProducerContext(observation.producerContext, finalized.producerContext) ||
    (observation.producerContextAfter !== undefined &&
      !sameCatalogProducerContext(observation.producerContext, observation.producerContextAfter))
  )
    throw new Error("prior catalog producer context differs");
  const expected = plan.conditions.map((condition) => condition.conditionId);
  const actual = jsonArray(observation.conditions, "prior observation conditions").map((value) =>
    jsonText(jsonRecord(value, "prior observation condition").conditionId, "condition id"),
  );
  if (actual.length !== expected.length || new Set(actual).size !== actual.length)
    throw new Error("prior observation condition inventory is incomplete or duplicated");
  if (actual.some((conditionId, index) => conditionId !== expected[index]))
    throw new Error("prior observation condition order differs from the plan");
}
export function jsonArray(value: JsonValue | undefined, label: string): JsonValue[] {
  if (!Array.isArray(value)) throw new Error(`${label} is not an array`);
  return value;
}
export function jsonText(value: JsonValue | undefined, label: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`${label} is invalid`);
  return value;
}
export function absolutePath(value: JsonValue | undefined, label: string): string {
  const resolved = jsonText(value, label);
  if (!path.isAbsolute(resolved)) throw new Error(`${label} must be absolute`);
  return resolved;
}

import type { CatalogCaptureProducerContext } from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import type { StageViewport } from "./stage-score";
export interface StageScoreSuiteCondition {
  conditionId: string;
  caseId: string;
  state: string;
  viewport: StageViewport;
  sourceSha256: string;
  binarySha256: string;
  binaryPath: string;
  operationKind: string;
  targetSelector?: string;
  rawKrrReportPath: string;
  rawKrrReportSha256: string;
  candidate: JsonValue;
}
export interface TrustedSuiteCondition
  extends Omit<StageScoreSuiteCondition, "candidate" | "rawKrrReportPath" | "rawKrrReportSha256"> {
  operationKind: string;
  targetSelector?: string;
  chromeReceiptPath: string;
  chromeReceiptSha256: string;
  trusted: JsonValue;
}
export interface StageScoreSuiteManifest {
  profile: "stage90-suite";
  threshold: 90;
  acceptance: false;
  catalogPath: string;
  catalogSha256: string;
  conditions: StageScoreSuiteCondition[];
}
export interface CatalogStage90ConditionPlan {
  profile: "krr-html84-condition-plan-v1";
  acceptance: false;
  catalogPath: string;
  catalogSha256: string;
  conditions: Array<{
    conditionId: string;
    caseId: string;
    state: string;
    operationKind: string;
    targetSelector?: string;
    viewport: StageViewport;
    fixturePath: string;
    sourceSha256: string;
  }>;
}
export interface CatalogRawStage90Result {
  conditionId: string;
  krrCapturePath: string;
  krrCaptureSha256: string;
  chromeCapturePath: string;
  chromeCaptureSha256: string;
  chromeReceiptPath: string;
  chromeReceiptSha256: string;
  score: number;
  rmseScore: number;
  maeScore: number;
  state: JsonValue;
}
export interface CatalogRawStage90ReuseContext {
  planPath: string;
  binaryPath: string;
  chromeExecutablePath: string;
  chromeExecutableSha256: string;
  chromeRuntimeVersion: string;
  producerContext: CatalogCaptureProducerContext;
}
export interface CatalogRawStage90ReuseResult {
  reusableConditionIds: string[];
  rejected: Array<{ conditionId: string; reason: string }>;
}
export function requiredTuples(catalog: {
  scriptCases: CatalogCase[];
  visualAspects: CatalogCase[];
}): Set<string> {
  const result = new Set<string>();
  const viewports = [
    { width: 1280, height: 900, scale: 1 },
    { width: 960, height: 720, scale: 1 },
    { width: 620, height: 900, scale: 1 },
  ];
  for (const entry of [...catalog.visualAspects, ...catalog.scriptCases]) {
    const states =
      entry.mode === "script" ? [entry.expectedStateId ?? ""] : (entry.boundaryStates ?? []);
    for (const state of states)
      for (const viewport of viewports) result.add(tupleKey(entry.id, state, viewport));
  }
  return result;
}
export function tupleKey(caseId: string, state: string, viewport: StageViewport): string {
  return `${caseId}/${state}/${viewport.width}x${viewport.height}@${viewport.scale}`;
}
export function record(value: JsonValue | undefined, name: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`invalid ${name}`);
  return value;
}

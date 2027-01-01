import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import type {
  CatalogCase,
  FeatureCaseResult,
  FeatureCatalog,
  FeatureResultStatus,
} from "./feature-catalog-case";
import { isRecord } from "./feature-catalog-load";

export type {
  CatalogCase,
  CatalogMode,
  FeatureCaseResult,
  FeatureCatalog,
  FeatureResultStatus,
} from "./feature-catalog-case";
export { assertCatalogComplete, loadFeatureCatalog } from "./feature-catalog-load";
export function assertFeatureResultsComplete(
  catalog: FeatureCatalog,
  results: FeatureCaseResult[],
): void {
  const cases = [...catalog.visualAspects, ...catalog.scriptCases];
  const byId = new Map(results.map((result) => [result.caseId, result]));
  if (byId.size !== results.length) throw new Error("duplicate feature result");
  for (const entry of cases) {
    const result = byId.get(entry.id);
    if (!result) throw new Error(`unrun feature case: ${entry.id}`);
    if (result.status !== "passed") throw new Error(`feature case is not passed: ${entry.id}`);
    for (const feature of entry.features) {
      if (result.features[feature] !== "passed")
        throw new Error(`feature is not verified: ${entry.id}/${feature}`);
    }
  }
  validateExtraResults(cases, results);
}
export function readFeatureResults(resultsPath: string): FeatureCaseResult[] {
  const value = JSON.parse(fs.readFileSync(path.resolve(resultsPath), "utf8")) as JsonValue;
  if (!Array.isArray(value)) throw new Error(`invalid feature results: ${resultsPath}`);
  return value.map((entry) => {
    if (!isRecord(entry) || typeof entry.caseId !== "string" || entry.caseId.length === 0)
      throw new Error(`invalid feature result case: ${resultsPath}`);
    if (entry.status !== "passed" && entry.status !== "failed" && entry.status !== "unverified")
      throw new Error(`invalid feature result status: ${entry.caseId}`);
    if (!isRecord(entry.features))
      throw new Error(`invalid feature result features: ${entry.caseId}`);
    const features: Record<string, FeatureResultStatus> = {};
    for (const [feature, status] of Object.entries(entry.features)) {
      if (status !== "passed" && status !== "failed" && status !== "unverified")
        throw new Error(`invalid feature result feature status: ${entry.caseId}/${feature}`);
      features[feature] = status;
    }
    return { caseId: entry.caseId, status: entry.status, features };
  });
}
export function assertFeatureResultReportsComplete(
  catalog: FeatureCatalog,
  visualResultsPath: string,
  scriptResultsPath: string,
): void {
  assertFeatureResultsComplete(catalog, [
    ...readFeatureResults(visualResultsPath),
    ...readFeatureResults(scriptResultsPath),
  ]);
}
function validateExtraResults(cases: CatalogCase[], results: FeatureCaseResult[]): void {
  for (const result of results) {
    if (!cases.some((entry) => entry.id === result.caseId))
      throw new Error(`extra feature result: ${result.caseId}`);
    if (!Object.values(result.features).every((status) => status === "passed"))
      throw new Error(`feature result contains unverified status: ${result.caseId}`);
  }
}
export function readExpectedState(fixturePath: string, stateId = "expected-state"): JsonValue {
  const source = fs.readFileSync(path.resolve(fixturePath), "utf8");
  const match = source.match(
    new RegExp(`<script[^>]+id=["']${stateId}["'][^>]*>([\\s\\S]*?)</script>`),
  );
  if (!match?.[1]) throw new Error(`missing expected state ${stateId}: ${fixturePath}`);
  return JSON.parse(match[1]) as JsonValue;
}

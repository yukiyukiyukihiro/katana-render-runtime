import fs from "node:fs";
import path from "node:path";
import { assertCatalogManifestBinaryProof } from "./catalog-capture-binary";
import { stableJson } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { STAGE90_THRESHOLD, type StageViewport } from "./stage-score";
import {
  type CatalogStage90ConditionPlan,
  record,
} from "./stage-score-suite-catalog-stage90condition-plan";
import { createCatalogStage90ConditionPlan } from "./stage-score-suite-required-tuples";
export function assertRawCaptureManifest(
  manifest: { [key: string]: JsonValue },
  plan: CatalogStage90ConditionPlan,
  planPathValue: string,
): void {
  const planPath = fs.realpathSync(planPathValue);
  const binaryPath = path.resolve(text(manifest.binaryPath, "capture binary path"));
  assertCatalogManifestBinaryProof(manifest);
  if (
    manifest.profile !== "catalog-stage90-captures" ||
    manifest.threshold !== STAGE90_THRESHOLD ||
    manifest.acceptance !== false ||
    path.resolve(text(manifest.catalogPath, "capture catalog path")) !== plan.catalogPath ||
    manifest.catalogSha256 !== plan.catalogSha256 ||
    path.resolve(text(manifest.planPath, "capture plan path")) !== planPath ||
    manifest.planSha256 !== sha256File(planPath) ||
    path.resolve(text(manifest.catalogPath, "capture catalog path")) !==
      path.resolve("tests/fixtures/html/feature-catalog.json") ||
    fs.realpathSync(binaryPath) !== binaryPath ||
    sha256File(binaryPath) !== sha(text(manifest.binarySha256, "capture binary SHA"))
  )
    throw new Error("catalog raw capture manifest identity differs");
}
export function assertRawCaptureTuple(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  capture: { [key: string]: JsonValue },
  manifest: { [key: string]: JsonValue },
): void {
  if (capture.status !== "captured")
    throw new Error(`catalog raw capture is not verified: ${condition.conditionId}`);
  assertCatalogCaptureIdentity(
    condition,
    capture,
    text(manifest.binarySha256, "capture binary SHA"),
  );
  const fontObservation = record(capture.fontIdentityObservation, "font identity observation");
  if (
    capture.fontIdentityRequestConditionId !== condition.conditionId ||
    fontObservation.status !== "observed" ||
    records(fontObservation.unknownReasons, "font identity unknown reasons").length !== 0
  )
    throw new Error(`catalog raw capture tuple differs: ${condition.conditionId}`);
}
export function assertCatalogCaptureIdentity(
  condition: CatalogStage90ConditionPlan["conditions"][number],
  capture: { [key: string]: JsonValue },
  binarySha256: string,
): void {
  if (
    capture.conditionId !== condition.conditionId ||
    capture.caseId !== condition.caseId ||
    capture.state !== condition.state ||
    capture.operationKind !== condition.operationKind ||
    capture.targetSelector !== condition.targetSelector ||
    capture.sourceSha256 !== condition.sourceSha256 ||
    capture.binarySha256 !== binarySha256 ||
    stableJson(capture.viewport as JsonValue) !==
      stableJson({
        width: condition.viewport.width,
        height: condition.viewport.height,
        scale: condition.viewport.scale,
      })
  )
    throw new Error(`catalog raw capture identity differs: ${condition.conditionId}`);
}
export function assertCatalogStage90ConditionPlan(
  value: JsonValue,
  catalogPath = "tests/fixtures/html/feature-catalog.json",
): CatalogStage90ConditionPlan {
  const plan = record(value, "catalog stage90 condition plan");
  if (plan.profile !== "krr-html84-condition-plan-v1" || plan.acceptance !== false)
    throw new Error("invalid catalog stage90 condition plan profile");
  const expected = createCatalogStage90ConditionPlan(catalogPath);
  if (
    path.resolve(text(plan.catalogPath, "catalog plan path")) !== expected.catalogPath ||
    plan.catalogSha256 !== expected.catalogSha256
  )
    throw new Error("catalog stage90 plan source differs");
  const supplied = records(plan.conditions, "catalog plan conditions");
  if (supplied.length !== expected.conditions.length)
    throw new Error("catalog stage90 plan condition coverage is incomplete");
  const byId = new Map(
    supplied.map((condition) => [text(condition.conditionId, "plan condition id"), condition]),
  );
  if (byId.size !== supplied.length)
    throw new Error("catalog stage90 plan has duplicate conditions");
  for (const condition of expected.conditions) {
    const actual = byId.get(condition.conditionId);
    if (!actual) throw new Error(`catalog stage90 plan is missing: ${condition.conditionId}`);
    if (
      actual.caseId !== condition.caseId ||
      actual.state !== condition.state ||
      actual.operationKind !== condition.operationKind ||
      actual.targetSelector !== condition.targetSelector ||
      !sameViewport(actual.viewport, condition.viewport) ||
      path.resolve(text(actual.fixturePath, "fixture path")) !== condition.fixturePath ||
      actual.sourceSha256 !== condition.sourceSha256
    )
      throw new Error(`catalog stage90 plan tuple or source differs: ${condition.conditionId}`);
  }
  return expected;
}
export function sameViewport(value: JsonValue | undefined, expected: StageViewport): boolean {
  const viewport = record(value, "image viewport");
  return (
    viewport.width === expected.width &&
    viewport.height === expected.height &&
    viewport.scale === expected.scale
  );
}
export function records(
  value: JsonValue | undefined,
  name: string,
): Array<{ [key: string]: JsonValue }> {
  if (!Array.isArray(value) || value.some((item) => !isRecord(item)))
    throw new Error(`invalid ${name}`);
  return value as Array<{ [key: string]: JsonValue }>;
}
function isRecord(value: JsonValue): value is { [key: string]: JsonValue } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function text(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}
export function sha(value: string): string {
  if (!/^[0-9a-f]{64}$/.test(value)) throw new Error("invalid SHA-256");
  return value;
}

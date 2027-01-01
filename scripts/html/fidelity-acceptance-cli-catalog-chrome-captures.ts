import fs from "node:fs";
import path from "node:path";
import {
  currentCatalogBuild,
  freezeCatalogBinary,
  resumeCatalogBinary,
} from "./catalog-capture-binary";
import { catalogFontAcceptance } from "./catalog-font-equivalence";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import {
  jsonText,
  readCatalogChromeInputs,
  validateCatalogFontProbe,
} from "./fidelity-acceptance-cli-catalog-font-probe";
import { validateCatalogFontEquivalence } from "./fidelity-acceptance-cli-compare-font-identity-receipts";
import type { CatalogCapturePlan } from "./fidelity-acceptance-cli-mode-schema";
import { validatedCatalogScoreCondition } from "./fidelity-acceptance-cli-validated-catalog-score-condition";
import {
  assertCatalogStage90ConditionPlan,
  createCatalogStage90ConditionPlan,
  validateCatalogRawStage90Captures,
} from "./stage-score-suite";
import { runCatalogStage90Captures } from "./visual-state-fidelity";
export function writeCatalogStage90Plan(output: string): void {
  const serialized = JSON.stringify(createCatalogStage90ConditionPlan(), null, 2);
  assertCatalogStage90ConditionPlan(JSON.parse(serialized) as JsonValue);
  fs.writeFileSync(output, `${serialized}\n`, { flag: "wx" });
  const written = JSON.parse(fs.readFileSync(output, "utf8")) as JsonValue;
  assertCatalogStage90ConditionPlan(written);
}
export function validateCatalogChromeCaptures(
  captureManifestPath: string,
  conditionPlanPath: string,
): JsonValue {
  const { manifest, manifestPath, manifestSha256, plan, planPath, planSha256 } =
    readCatalogChromeInputs(captureManifestPath, conditionPlanPath);
  const captures = jsonRecords(manifest.conditions, "capture conditions");
  const scores = validateCatalogRawStage90Captures(
    manifest,
    JSON.parse(fs.readFileSync(planPath, "utf8")) as JsonValue,
    planPath,
  );
  const fontProbe = validateCatalogFontProbe(manifest);
  const capturesById = new Map(
    captures.map((capture) => [jsonText(capture.conditionId, "condition id"), capture]),
  );
  const validated = scores.map((score) => {
    const capture = capturesById.get(score.conditionId);
    if (!capture) throw new Error(`catalog capture is missing: ${score.conditionId}`);
    return validatedCatalogScoreCondition(capture, score);
  });
  const fontEquivalence = validateCatalogFontEquivalence(
    plan.conditions.map((condition) => condition.conditionId),
    captures,
    fontProbe,
  );
  const acceptance = catalogFontAcceptance(
    scores.map((score) => score.score),
    plan.conditions.length,
    fontEquivalence.established,
    fontEquivalence.rejected,
  );
  return {
    schema: "krr-html84-independent-stage90-validation-v1",
    acceptance: acceptance.acceptance,
    threshold: 90,
    measurement: "not-performed",
    fontIdentityEquivalence: acceptance.fontIdentityEquivalence,
    fontIdentityDiagnostics: fontEquivalence.rejected,
    fontIdentityProbe: fontProbe.report,
    manifestPath,
    manifestSha256,
    planPath,
    planSha256,
    conditions: validated,
  } as unknown as JsonValue;
}
export async function runCatalogCapture(plan: CatalogCapturePlan): Promise<void> {
  const prior =
    plan.resume &&
    resumeCatalogBinary(
      plan.buildReport,
      plan.resume.observationManifestPath,
      plan.resume.finalizedManifestPath,
    );
  const binaryProof = prior
    ? prior.proof
    : freezeCatalogBinary(plan.buildReport, path.resolve(plan.output));
  const binary = prior ? prior.binary : path.join(path.dirname(binaryProof.path), "runtime-tests");
  const currentBuild = prior ? prior.currentBuild : currentCatalogBuild(plan.buildReport);
  await runCatalogStage90Captures(
    binary,
    plan.conditionPlan,
    plan.output,
    plan.resume,
    plan.chromeExecutable,
    binaryProof,
    currentBuild,
  );
}

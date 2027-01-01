import fs from "node:fs";
import path from "node:path";
import {
  currentCatalogBuild,
  freezeCatalogBinary,
  validateCatalogBinaryClosure,
} from "./catalog-capture-binary";
import { reportCatalogSystemFonts } from "./catalog-chrome-system-font-diagnostic";
import type { FontInstanceSetDifference } from "./catalog-font-equivalence";
import { catalogStage90RejectionDiagnostics } from "./catalog-stage90-rejection-diagnostics";
import { runDynamicFidelity } from "./dynamic-fidelity";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import {
  runCatalogCapture,
  validateCatalogChromeCaptures,
  writeCatalogStage90Plan,
} from "./fidelity-acceptance-cli-catalog-chrome-captures";
import { jsonRecord, validateCatalogFontProbe } from "./fidelity-acceptance-cli-catalog-font-probe";
import { validateFontIdentityCondition } from "./fidelity-acceptance-cli-compare-font-identity-receipts";
import { indexFontIdentityConditions } from "./fidelity-acceptance-cli-font-identity-request-binding";
import type { CatalogDiagnosticCapturePlan } from "./fidelity-acceptance-cli-mode-schema";
import {
  fidelityAcceptancePlan,
  validateReports,
} from "./fidelity-acceptance-cli-reports-mode-plan";
import { assertStageScoreSuite } from "./stage-score-suite";
import { tocBinaryFromBuildReport } from "./toc-fidelity";
import {
  captureChromeCatalogCondition,
  jsonResourceFiles,
  runCatalogStage90DiagnosticCaptures,
  runInputStateFidelity,
} from "./visual-state-fidelity";

export { validateCatalogChromeCaptures } from "./fidelity-acceptance-cli-catalog-chrome-captures";
export type { FidelityAcceptancePlan } from "./fidelity-acceptance-cli-plan";
export { fidelityAcceptancePlan } from "./fidelity-acceptance-cli-reports-mode-plan";
export { jsonResourceFiles };
export async function runFidelityAcceptance(argv: readonly string[]): Promise<void> {
  const plan = fidelityAcceptancePlan(argv);
  if (plan.kind === "reports") {
    validateReports(plan);
    return;
  }
  if (plan.kind === "catalog-stage90-validate") {
    const candidate = JSON.parse(fs.readFileSync(plan.candidateSuite, "utf8")) as JsonValue;
    const trusted = JSON.parse(fs.readFileSync(plan.trustedPlan, "utf8")) as JsonValue;
    assertStageScoreSuite(candidate, trusted);
    return;
  }
  if (plan.kind === "catalog-stage90-validate-binary-closure") {
    process.stdout.write(`${JSON.stringify(validateCatalogBinaryClosure(plan.request))}\n`);
    return;
  }
  if (plan.kind === "catalog-stage90-validate-captures") {
    const envelope = validateCatalogChromeCaptures(plan.captureManifest, plan.conditionPlan);
    process.stdout.write(`${JSON.stringify(envelope)}\n`);
    return;
  }
  if (plan.kind === "catalog-stage90-plan") {
    writeCatalogStage90Plan(plan.output);
    return;
  }
  if (plan.kind === "catalog-stage90-capture") {
    await runCatalogCapture(plan);
    return;
  }
  if (plan.kind === "catalog-stage90-diagnostic-capture") {
    await runCatalogDiagnosticCapture(plan);
    return;
  }
  if (plan.kind === "catalog-stage90-system-fonts") {
    await reportCatalogSystemFonts(plan.observer, async (browser, entry, tuple, screenshot) => {
      const capture = await captureChromeCatalogCondition(
        browser,
        entry,
        tuple.state,
        screenshot,
        tuple.viewport,
        tuple.conditionId,
        tuple.sourceSha256,
      );
      return capture.fontIdentityObservation.selectedFonts;
    });
    return;
  }
  const binary = tocBinaryFromBuildReport(plan.buildReport);
  const capture = plan.kind === "input-state" ? runInputStateFidelity : runDynamicFidelity;
  if (plan.options) await capture(binary, plan.output, plan.threshold, plan.options);
  else await capture(binary, plan.output, plan.threshold);
}
async function runCatalogDiagnosticCapture(plan: CatalogDiagnosticCapturePlan): Promise<void> {
  const binaryProof = freezeCatalogBinary(plan.buildReport, path.resolve(plan.output));
  const binary = path.join(path.dirname(binaryProof.path), "runtime-tests");
  const currentBuild = currentCatalogBuild(plan.buildReport);
  const finalized = await runCatalogStage90DiagnosticCaptures(
    binary,
    plan.conditionPlan,
    plan.output,
    plan.diagnosticConditions,
    plan.chromeExecutable,
    binaryProof,
    currentBuild,
  );
  reportCatalogDiagnosticFontChecks(finalized, plan.diagnosticConditions);
}
function reportCatalogDiagnosticFontChecks(
  finalized: JsonValue,
  testedConditionIds: string[],
): void {
  const manifest = jsonRecord(finalized, "diagnostic capture manifest");
  const captures = jsonRecords(manifest.conditions, "diagnostic capture conditions");
  const probe = validateCatalogFontProbe(manifest);
  const indexed = indexFontIdentityConditions(captures, probe);
  const instanceDifferences: { conditionId: string; difference: FontInstanceSetDifference }[] = [];
  const validated = testedConditionIds.map((conditionId) => {
    const capture = indexed.captures.get(conditionId);
    const request = indexed.requests.get(conditionId);
    const response = indexed.responses.get(conditionId);
    if (!capture || !request || !response)
      throw new Error("Diagnostic font evidence is incomplete");
    if (capture.status !== "captured") return capture;
    const reason = validateFontIdentityCondition(
      conditionId,
      capture,
      request,
      response,
      probe,
      (difference) => instanceDifferences.push({ conditionId, difference }),
    );
    return reason === null
      ? capture
      : {
          ...capture,
          status: "unverified",
          fontIdentityFailureStage: "font-reconciliation-provenance",
          fontIdentityUnknownReasons: [reason],
        };
  });
  const rejections = catalogStage90RejectionDiagnostics(testedConditionIds, validated);
  console.info(
    JSON.stringify({
      ...rejections,
      profile: "selected-conditions",
      acceptance: false,
      testedConditionIds,
      ...(instanceDifferences.length > 0 ? { instanceDifferences } : {}),
    }),
  );
}
if (import.meta.main) await runFidelityAcceptance(process.argv.slice(2));

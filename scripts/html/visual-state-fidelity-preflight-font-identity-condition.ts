import type { FontReconciliationRejectionStage } from "./catalog-stage90-rejection-diagnostics";
import { parseChromeObserverFontFaces } from "./chromium-observer-font-pins";
import type { JsonValue } from "./dynamic-state";
import type { Html84ConditionIdentity } from "./stage-score";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite";
import { jsonNumber } from "./visual-state-fidelity-catalog-stage90observation";
import {
  type ChromeFontIdentityCapture,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
import { sameJson } from "./visual-state-fidelity-filter-observer-reusable-conditions";
import {
  type ChromeFontIdentityResponseCapture,
  resourceBodiesStillMatch,
  stringArray,
} from "./visual-state-fidelity-font-identity-response";
import { jsonResourceFiles, jsonSelectedFonts } from "./visual-state-fidelity-json-resource-files";
import { jsonText } from "./visual-state-fidelity-observation-manifest";
export function preflightFontIdentityCondition(
  row: Record<string, JsonValue>,
  conditionId: string,
  request: ChromeFontIdentityCapture,
  result: ChromeFontIdentityResponseCapture,
  requestRef: Record<string, JsonValue>,
) {
  const observation = jsonRecord(row.fontIdentityObservation, "font identity observation");
  const reasons = [
    ...stringArray(observation.unknownReasons, "CDP unknown reasons"),
    ...result.unknownReasons,
  ];
  const resourceProvenance = jsonRecord(row.resourceProvenance, "resource provenance");
  const observedResources = jsonResourceFiles(resourceProvenance.requests);
  const observedFonts = jsonSelectedFonts(observation.selectedFonts);
  let preflightRejection: FontReconciliationRejectionStage | undefined;
  if (
    result.conditionId !== conditionId ||
    row.fontIdentityRequestConditionId !== conditionId ||
    row.fontIdentityRequestPath !== requestRef.path ||
    row.fontIdentityRequestSha256 !== requestRef.sha256 ||
    row.fontIdentityRequestSizeBytes !== requestRef.sizeBytes
  )
    preflightRejection = "font-reconciliation-request-binding";
  else if (
    !sameJson(observedResources, request.resourceFiles) ||
    resourceProvenance.inventoryComplete !== true
  )
    preflightRejection = "font-reconciliation-resource-inventory";
  else if (
    !sameJson(
      observedFonts.map((font) => ({ ...font })) as unknown as JsonValue,
      request.selectedFonts.map((font) => ({ ...font })) as unknown as JsonValue,
    ) ||
    !sameJson(
      parseChromeObserverFontFaces(row.observerFaces) as unknown as JsonValue,
      (request.observerFaces ?? []) as unknown as JsonValue,
    ) ||
    observation.status !== "observed"
  )
    preflightRejection = "font-reconciliation-selected-fonts";
  else if (result.status !== "resolved")
    preflightRejection = "font-reconciliation-probe-unresolved";
  else if (
    reasons.length > 0 ||
    result.fontProvenance.length === 0 ||
    result.fontProvenance.length !== request.selectedFonts.length
  )
    preflightRejection = "font-reconciliation-probe-result";
  else if (!resourceBodiesStillMatch(request.resourceFiles))
    preflightRejection = "font-reconciliation-resource-digest";
  return { preflightRejection, resourceProvenance, reasons };
}
export function conditionIdentity(
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  row: Record<string, JsonValue>,
): Html84ConditionIdentity {
  const viewport = jsonRecord(row.viewport, "capture viewport");
  const binarySha256 = jsonText(row.binarySha256, "capture binary SHA");
  return {
    conditionId: tuple.conditionId,
    caseId: tuple.caseId,
    state: tuple.state,
    operationKind: tuple.operationKind,
    ...(tuple.targetSelector ? { targetSelector: tuple.targetSelector } : {}),
    viewport: {
      width: jsonNumber(viewport.width, "viewport width"),
      height: jsonNumber(viewport.height, "viewport height"),
      scale: jsonNumber(viewport.scale, "viewport scale"),
    },
    sourceSha256: tuple.sourceSha256,
    binarySha256,
  };
}

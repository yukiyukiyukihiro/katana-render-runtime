import { z } from "zod";
import {
  compareCatalogFontFaces,
  compareChromiumFontInstancesToLayoutRuns,
  type FontInstanceSetDifference,
} from "./catalog-font-equivalence";
import { readChromiumFontBinding } from "./chromium-font-binding";
import { assertChromeObserverFontFaceBindings } from "./chromium-observer-font-pins";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import { jsonText } from "./fidelity-acceptance-cli-catalog-font-probe";
import {
  assertFontIdentityRequestBinding,
  type FontIdentityConditionIndex,
  indexFontIdentityConditions,
  readFontReadiness,
  readPinnedJsonRecord,
  sameConditionOrder,
  sameJson,
} from "./fidelity-acceptance-cli-font-identity-request-binding";
import type { CatalogFontProbeValidation } from "./fidelity-acceptance-cli-plan";
import { rejectAllFontConditions } from "./fidelity-acceptance-cli-validated-catalog-score-condition";
import { jsonSelectedFonts } from "./visual-state-fidelity";
export function validateCatalogFontEquivalence(
  conditionIds: readonly string[],
  captures: readonly { [key: string]: JsonValue }[],
  probe: CatalogFontProbeValidation,
): { established: boolean; rejected: Array<{ conditionId: string; reason: string }> } {
  const rejected: Array<{ conditionId: string; reason: string }> = [];
  if (conditionIds.length !== 84 || new Set(conditionIds).size !== conditionIds.length)
    return rejectAllFontConditions(conditionIds, "condition plan is incomplete or duplicated");
  let indexed: FontIdentityConditionIndex;
  try {
    indexed = indexFontIdentityConditions(captures, probe);
  } catch {
    return rejectAllFontConditions(
      conditionIds,
      "font identity condition records are duplicated or invalid",
    );
  }
  if (
    indexed.captures.size !== conditionIds.length ||
    indexed.requests.size !== conditionIds.length ||
    indexed.responses.size !== conditionIds.length ||
    !sameConditionOrder(captures, conditionIds) ||
    !sameConditionOrder(probe.requestCaptures, conditionIds) ||
    !sameConditionOrder(probe.responseCaptures, conditionIds)
  )
    return rejectAllFontConditions(conditionIds, "font identity condition coverage is incomplete");

  for (const conditionId of conditionIds) {
    const capture = indexed.captures.get(conditionId);
    const requestCapture = indexed.requests.get(conditionId);
    const responseCapture = indexed.responses.get(conditionId);
    if (!capture || !requestCapture || !responseCapture) {
      rejected.push({ conditionId, reason: "font identity condition is missing" });
      continue;
    }
    const reason = validateFontIdentityCondition(
      conditionId,
      capture,
      requestCapture,
      responseCapture,
      probe,
    );
    if (reason !== null) rejected.push({ conditionId, reason });
  }
  return { established: rejected.length === 0, rejected };
}
export function validateFontIdentityCondition(
  conditionId: string,
  capture: { [key: string]: JsonValue },
  requestCapture: { [key: string]: JsonValue },
  responseCapture: { [key: string]: JsonValue },
  probe: CatalogFontProbeValidation,
  reportInstanceDifference?: (difference: FontInstanceSetDifference) => void,
): string | null {
  try {
    assertFontIdentityRequestBinding(conditionId, capture, requestCapture, responseCapture, probe);
    const reason = compareFontIdentityReceipts(
      conditionId,
      capture,
      requestCapture,
      responseCapture,
      reportInstanceDifference,
    );
    return reason;
  } catch (error) {
    return error instanceof Error ? error.message : "font identity is invalid";
  }
}
function compareFontIdentityReceipts(
  conditionId: string,
  capture: { [key: string]: JsonValue },
  requestCapture: { [key: string]: JsonValue },
  responseCapture: { [key: string]: JsonValue },
  reportInstanceDifference?: (difference: FontInstanceSetDifference) => void,
): string | null {
  const krr = readPinnedJsonRecord(
    jsonText(capture.krrReportPath, "KRR report path"),
    jsonText(capture.krrReportSha256, "KRR report SHA"),
  );
  const chrome = readPinnedJsonRecord(
    jsonText(capture.chromeReceiptPath, "Chrome receipt path"),
    jsonText(capture.chromeReceiptSha256, "Chrome receipt SHA"),
  );
  const captureReadiness = readFontReadiness(capture.fontReadiness);
  const chromeReadiness = readFontReadiness(chrome.fontReadiness);
  if (
    krr.conditionId !== conditionId ||
    chrome.conditionId !== conditionId ||
    chrome.status !== "observed" ||
    !sameJson(captureReadiness, chromeReadiness) ||
    !sameJson(chrome.resourceProvenance, capture.resourceProvenance) ||
    !sameJson(chrome.fontProvenance, responseCapture.fontProvenance)
  )
    throw new Error("font identity response differs from the strict Chrome receipt");
  const trace =
    chrome.traceBinding === undefined
      ? undefined
      : readChromiumFontBinding(chrome.traceBinding, {
          conditionId,
          sourceSha256: jsonText(capture.sourceSha256, "condition source SHA"),
          viewport: z
            .object({ width: z.number(), height: z.number(), scale: z.number() })
            .strict()
            .parse(chrome.viewport),
          browserExecutablePath: jsonText(chrome.browserExecutablePath, "Chrome executable"),
          browserExecutableSha256: jsonText(
            chrome.browserExecutableSha256,
            "Chrome executable SHA",
          ),
          capturePath: jsonText(chrome.capturePath, "Chrome capture"),
          captureSha256: jsonText(chrome.captureSha256, "Chrome capture SHA"),
        });
  assertChromeObserverFontFaceBindings(
    requestCapture.observerFaces,
    jsonSelectedFonts(requestCapture.selectedFonts),
    trace,
    jsonRecords(responseCapture.fontProvenance, "response font provenance"),
  );
  const comparison = trace
    ? compareChromiumFontInstancesToLayoutRuns(
        trace.instances,
        krr.fontProvenance,
        reportInstanceDifference,
      )
    : compareCatalogFontFaces(krr.fontProvenance, chrome.fontProvenance);
  return comparison.established
    ? null
    : (comparison.reason ?? "physical font equivalence is not established");
}

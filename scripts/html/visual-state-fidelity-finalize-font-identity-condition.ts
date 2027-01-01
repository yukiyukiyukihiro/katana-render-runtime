import fs from "node:fs";
import type { FontReconciliationRejectionStage } from "./catalog-stage90-rejection-diagnostics";
import { assertCoreTextPostScriptOrder, validateFontProvenance } from "./coretext-font-provenance";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { assertStrictHtml84ChromeReceipt, assertStrictHtml84KrrReceipt } from "./stage-score";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite";
import {
  type ChromeFontIdentityCapture,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
import type { ChromeFontIdentityResponseCapture } from "./visual-state-fidelity-font-identity-response";
import { jsonText } from "./visual-state-fidelity-observation-manifest";
import {
  conditionIdentity,
  preflightFontIdentityCondition,
} from "./visual-state-fidelity-preflight-font-identity-condition";
import { stableJson } from "./visual-state-fidelity-specs";
export function finalizeFontIdentityCondition(
  row: Record<string, JsonValue>,
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  request: ChromeFontIdentityCapture,
  result: ChromeFontIdentityResponseCapture,
  requestRef: Record<string, JsonValue>,
  responseRef: { path: string; sha256: string; sizeBytes: number },
): JsonValue {
  const { preflightRejection, resourceProvenance, reasons } = preflightFontIdentityCondition(
    row,
    tuple.conditionId,
    request,
    result,
    requestRef,
  );
  if (preflightRejection !== undefined)
    return {
      ...row,
      status: "unverified",
      fontIdentityResponsePath: responseRef.path,
      fontIdentityResponseSha256: responseRef.sha256,
      fontIdentityResponseSizeBytes: responseRef.sizeBytes,
      fontIdentityUnknownReasons: reasons,
      fontIdentityFailureStage: preflightRejection,
    } as unknown as JsonValue;

  let failureStage: FontReconciliationRejectionStage = "font-reconciliation-provenance";
  try {
    const verifiedFonts = validateFontProvenance(result.fontProvenance);
    assertCoreTextPostScriptOrder(
      verifiedFonts,
      request.selectedFonts.map((font) => font.postScriptName),
    );
    const expected = conditionIdentity(tuple, row);
    failureStage = "font-reconciliation-krr-receipt";
    const krr = assertStrictHtml84KrrReceipt(
      jsonText(row.krrReportPath, "KRR report path"),
      jsonText(row.krrReportSha256, "KRR report SHA"),
      expected,
    );
    failureStage = "font-reconciliation-chrome-receipt";
    const receiptPath = jsonText(row.chromeReceiptPath, "unknown Chrome receipt path");
    const receipt = jsonRecord(
      JSON.parse(fs.readFileSync(receiptPath, "utf8")) as JsonValue,
      "unknown Chrome receipt",
    );
    if (receipt.status !== "unknown" || receipt.resourceProvenance === undefined)
      throw new Error("prior Chrome receipt is not the expected unknown receipt");
    if (
      receipt.capturePath !== row.chromePath ||
      receipt.captureSha256 !== row.chromeSha256 ||
      stableJson(jsonRecord(receipt.resourceProvenance, "receipt resource provenance")) !==
        stableJson(resourceProvenance)
    )
      throw new Error("Chrome capture row differs from its original receipt");
    const identifiedReceipt = {
      ...receipt,
      status: "observed",
      fontProvenance: result.fontProvenance,
    } as Record<string, JsonValue>;
    delete identifiedReceipt.unknownReason;
    const identifiedPath = `${receiptPath.slice(0, -5)}-font-provenance-candidate.json`;
    fs.writeFileSync(identifiedPath, `${JSON.stringify(identifiedReceipt, null, 2)}\n`, {
      flag: "wx",
    });
    const identifiedSha = sha256File(identifiedPath);
    const chrome = assertStrictHtml84ChromeReceipt(identifiedPath, identifiedSha, expected);
    failureStage = "font-reconciliation-state";
    if (stableJson(chrome.state) !== stableJson(krr.state))
      throw new Error("Chrome and KRR state differ after font provenance resolution");
    const captured = {
      ...row,
      status: "captured",
      chromeCapturePath: chrome.capturePath,
      chromeCaptureSha256: chrome.captureSha256,
      chromeReceiptPath: identifiedPath,
      chromeReceiptSha256: identifiedSha,
      fontIdentityResponsePath: responseRef.path,
      fontIdentityResponseSha256: responseRef.sha256,
      fontIdentityResponseSizeBytes: responseRef.sizeBytes,
      krrCapturePath: krr.capturePath,
      krrCaptureSha256: krr.captureSha256,
      krrState: krr.state,
      chromeState: chrome.state,
      fontIdentityUnknownReasons: [],
    } as Record<string, JsonValue>;
    delete captured.unknownReason;
    return captured;
  } catch (error) {
    return {
      ...row,
      status: "unverified",
      unknownReason: String(error),
      fontIdentityResponsePath: responseRef.path,
      fontIdentityResponseSha256: responseRef.sha256,
      fontIdentityResponseSizeBytes: responseRef.sizeBytes,
      fontIdentityUnknownReasons: [String(error)],
      fontIdentityFailureStage:
        row.fontIdentityFailureStage === "krr-observation-unknown"
          ? "krr-observation-unknown"
          : failureStage,
    } as unknown as JsonValue;
  }
}

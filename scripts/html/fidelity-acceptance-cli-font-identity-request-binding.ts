import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import { stableJson } from "./dynamic-fidelity";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import { jsonRecord, jsonText } from "./fidelity-acceptance-cli-catalog-font-probe";
import type { CatalogFontProbeValidation } from "./fidelity-acceptance-cli-plan";
import { sha256File } from "./reference-capture";
import { jsonResourceFiles } from "./visual-state-fidelity";
export type FontIdentityConditionIndex = {
  captures: Map<string, { [key: string]: JsonValue }>;
  requests: Map<string, { [key: string]: JsonValue }>;
  responses: Map<string, { [key: string]: JsonValue }>;
};
export function indexFontIdentityConditions(
  captures: readonly { [key: string]: JsonValue }[],
  probe: CatalogFontProbeValidation,
): FontIdentityConditionIndex {
  return {
    captures: indexFontIdentityRows(captures, "capture"),
    requests: indexFontIdentityRows(probe.requestCaptures, "request"),
    responses: indexFontIdentityRows(probe.responseCaptures, "response"),
  };
}
function indexFontIdentityRows(
  rows: readonly { [key: string]: JsonValue }[],
  label: string,
): Map<string, { [key: string]: JsonValue }> {
  const result = new Map<string, { [key: string]: JsonValue }>();
  for (const row of rows) {
    const conditionId = jsonText(row.conditionId, `${label} condition id`);
    if (result.has(conditionId)) throw new Error(`${label} conditions are duplicated`);
    result.set(conditionId, row);
  }
  return result;
}
export function readFontReadiness(value: JsonValue | undefined): { status: "loaded" } {
  return z
    .object({ status: z.literal("loaded") })
    .strict()
    .parse(value);
}
export function assertFontIdentityRequestBinding(
  conditionId: string,
  capture: { [key: string]: JsonValue },
  requestCapture: { [key: string]: JsonValue },
  responseCapture: { [key: string]: JsonValue },
  probe: CatalogFontProbeValidation,
): void {
  const observationValue = capture.fontIdentityObservation;
  const resourceValue = capture.resourceProvenance;
  if (observationValue === undefined || resourceValue === undefined)
    throw new Error("font observation or resource provenance is missing");
  const observation = jsonRecord(observationValue, "font observation");
  const resources = jsonRecord(resourceValue, "resource provenance");
  readFontReadiness(capture.fontReadiness);
  if (
    capture.status !== "captured" ||
    capture.fontIdentityRequestConditionId !== conditionId ||
    capture.fontIdentityRequestPath !== probe.request.path ||
    capture.fontIdentityRequestSha256 !== probe.request.sha256 ||
    capture.fontIdentityRequestSizeBytes !== probe.request.size ||
    capture.fontIdentityResponsePath !== probe.response.path ||
    capture.fontIdentityResponseSha256 !== probe.response.sha256 ||
    capture.fontIdentityResponseSizeBytes !== probe.response.size ||
    observation.status !== "observed" ||
    resources.inventoryComplete !== true ||
    !hasNoStringReasons(capture.fontIdentityUnknownReasons) ||
    !hasNoStringReasons(observation.unknownReasons) ||
    !sameJson(requestCapture.selectedFonts, observation.selectedFonts) ||
    !sameJson(requestCapture.observerFaces ?? null, capture.observerFaces ?? null) ||
    !sameJson(
      requestCapture.resourceFiles,
      jsonResourceFiles(resources.requests) as unknown as JsonValue,
    ) ||
    jsonRecords(requestCapture.selectedFonts, "requested selected fonts").length !==
      jsonRecords(responseCapture.fontProvenance, "response font provenance").length ||
    responseCapture.status !== "resolved" ||
    !hasNoStringReasons(responseCapture.unknownReasons)
  )
    throw new Error("font identity request/response binding is not established");
}
export function readPinnedJsonRecord(
  filePath: string,
  expectedSha256: string,
): { [key: string]: JsonValue } {
  if (
    path.resolve(filePath) !== filePath ||
    fs.realpathSync(filePath) !== filePath ||
    fs.lstatSync(filePath).isSymbolicLink() ||
    !fs.statSync(filePath).isFile() ||
    sha256File(filePath) !== expectedSha256
  )
    throw new Error("font receipt physical pin differs");
  return jsonRecord(JSON.parse(fs.readFileSync(filePath, "utf8")) as JsonValue, "font receipt");
}
export function sameJson(left: JsonValue | undefined, right: JsonValue | undefined): boolean {
  return left !== undefined && right !== undefined && stableJson(left) === stableJson(right);
}
function hasNoStringReasons(value: JsonValue | undefined): boolean {
  return Array.isArray(value) && value.length === 0;
}
export function sameConditionOrder(
  rows: readonly { [key: string]: JsonValue }[],
  expected: readonly string[],
): boolean {
  return (
    rows.length === expected.length &&
    rows.every((row, index) => row.conditionId === expected[index])
  );
}

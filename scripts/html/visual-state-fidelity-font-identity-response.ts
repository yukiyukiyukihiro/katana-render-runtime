import { createHash } from "node:crypto";
import fs from "node:fs";
import { parseChromeObserverFontFaces } from "./chromium-observer-font-pins";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { jsonNumber } from "./visual-state-fidelity-catalog-stage90observation";
import {
  type ChromeFontIdentityCapture,
  type ChromeFontIdentityRequest,
  createChromeFontIdentityRequest,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
import { jsonResourceFiles, jsonSelectedFonts } from "./visual-state-fidelity-json-resource-files";
import { absolutePath, jsonArray, jsonText } from "./visual-state-fidelity-observation-manifest";
export interface ChromeFontIdentityResponseCapture {
  conditionId: string;
  status: string;
  fontProvenance: JsonValue[];
  unknownReasons: string[];
}
interface ChromeFontIdentityResponse {
  inventoryMethod: string;
  inventoryLimit: string;
  captures: ChromeFontIdentityResponseCapture[];
}
export function readVerifiedFontRequest(
  reference: Record<string, JsonValue>,
  expectedConditionIds: readonly string[],
): ChromeFontIdentityRequest {
  const requestPath = absolutePath(reference.path, "font request path");
  const bytes = fs.readFileSync(requestPath);
  if (
    createHash("sha256").update(bytes).digest("hex") !==
      jsonText(reference.sha256, "request SHA") ||
    bytes.length !== jsonNumber(reference.sizeBytes, "request size")
  )
    throw new Error("Chrome font identity request bytes differ from the capture manifest");
  const value = jsonRecord(
    JSON.parse(bytes.toString("utf8")) as JsonValue,
    "font identity request",
  );
  if (value.schema !== "krr-chrome-font-identity-request-v1")
    throw new Error("Chrome font identity request schema is invalid");
  const captures = jsonArray(value.captures, "font identity request captures").map((capture) => {
    const row = jsonRecord(capture, "font identity request capture");
    const observerFaces = parseChromeObserverFontFaces(row.observerFaces);
    return {
      conditionId: jsonText(row.conditionId, "request condition id"),
      selectedFonts: jsonSelectedFonts(row.selectedFonts),
      resourceFiles: jsonResourceFiles(row.resourceFiles),
      ...(observerFaces.length > 0 && { observerFaces }),
    };
  });
  return createChromeFontIdentityRequest(captures, expectedConditionIds);
}
export function verifyFontIdentityResponse(
  value: JsonValue,
  responseSha256: string,
  requestRef: Record<string, JsonValue>,
  expectedConditionIds: readonly string[],
): ChromeFontIdentityResponse {
  const response = jsonRecord(value, "font identity response");
  if (
    response.schema !== "krr-chrome-font-identity-response-v1" ||
    response.requestSha256 !== requestRef.sha256 ||
    !/^[a-f0-9]{64}$/.test(responseSha256)
  )
    throw new Error("Chrome font identity response does not match its request");
  const inventoryMethod = jsonText(response.inventoryMethod, "font inventory method");
  const inventoryLimit = jsonText(response.inventoryLimit, "font inventory limit");
  const captures = jsonArray(response.captures, "font identity response captures").map(
    (capture) => {
      const row = jsonRecord(capture, "font identity response capture");
      if (!Array.isArray(row.fontProvenance))
        throw new Error("Chrome font identity response provenance is invalid");
      const unknownReasons = jsonArray(row.unknownReasons, "font identity unknown reasons");
      if (!unknownReasons.every((reason) => typeof reason === "string"))
        throw new Error("Chrome font identity unknown reason is invalid");
      return {
        conditionId: jsonText(row.conditionId, "response condition id"),
        status: jsonText(row.status, "response condition status"),
        fontProvenance: row.fontProvenance,
        unknownReasons: unknownReasons as string[],
      };
    },
  );
  if (
    captures.length !== expectedConditionIds.length ||
    captures.some((capture, index) => capture.conditionId !== expectedConditionIds[index])
  )
    throw new Error("Chrome font identity response condition coverage differs from the plan");
  return { inventoryMethod, inventoryLimit, captures };
}
export function resourceBodiesStillMatch(
  resources: ChromeFontIdentityCapture["resourceFiles"],
): boolean {
  return resources.every(
    (resource) =>
      fs.existsSync(resource.bodyPath) && sha256File(resource.bodyPath) === resource.bytesSha256,
  );
}
export function stringArray(value: JsonValue | undefined, label: string): string[] {
  const items = jsonArray(value, label);
  if (!items.every((item) => typeof item === "string")) throw new Error(`${label} is invalid`);
  return items as string[];
}

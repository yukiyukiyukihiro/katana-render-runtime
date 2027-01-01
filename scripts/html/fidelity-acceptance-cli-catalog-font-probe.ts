import fs from "node:fs";
import path from "node:path";
import { assertCatalogManifestBinaryProof } from "./catalog-capture-binary";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import type { CatalogFontProbeValidation, PinnedProbeFile } from "./fidelity-acceptance-cli-plan";
import { sha256File } from "./reference-capture";
import { assertCatalogStage90ConditionPlan } from "./stage-score-suite";
export function validateCatalogFontProbe(manifest: {
  [key: string]: JsonValue;
}): CatalogFontProbeValidation {
  const probe = jsonRecord(manifest.fontIdentityProbe ?? null, "font identity probe pins");
  const request = validateProbeFile(probe.request, "font identity request", true);
  const response = validateProbeFile(probe.response, "font identity response", true);
  const binary = validateProbeFile(probe.binary, "font identity probe binary", false);
  const requestBody = jsonRecord(
    JSON.parse(
      fs.readFileSync(jsonText(request.path, "font identity request path"), "utf8"),
    ) as JsonValue,
    "font identity request",
  );
  if (requestBody.schema !== "krr-chrome-font-identity-request-v1")
    throw new Error("font identity request schema is invalid");
  const requestCaptures = jsonRecords(requestBody.captures, "font identity request captures");
  const responseBody = jsonRecord(
    JSON.parse(
      fs.readFileSync(jsonText(response.path, "font identity response path"), "utf8"),
    ) as JsonValue,
    "font identity response",
  );
  if (
    responseBody.schema !== "krr-chrome-font-identity-response-v1" ||
    responseBody.requestSha256 !== jsonText(request.sha256, "font identity request SHA")
  )
    throw new Error("font identity response does not bind its request");
  const report = {
    request,
    response,
    binary,
    inventoryMethod: jsonText(responseBody.inventoryMethod, "font inventory method"),
    inventoryLimit: jsonText(responseBody.inventoryLimit, "font inventory limit"),
  } as unknown as JsonValue;
  return {
    report,
    request,
    response,
    requestCaptures,
    responseCaptures: jsonRecords(responseBody.captures, "font identity response captures"),
  };
}
function validateProbeFile(
  value: JsonValue | undefined,
  name: string,
  withSize: boolean,
): PinnedProbeFile {
  const pin = jsonRecord(value ?? null, name);
  const filePath = jsonText(pin.path, `${name} path`);
  const checksum = jsonText(pin.sha256, `${name} SHA`);
  const resolved = path.resolve(filePath);
  if (
    resolved !== filePath ||
    fs.realpathSync(filePath) !== filePath ||
    !fs.statSync(filePath).isFile()
  )
    throw new Error(`${name} is not a canonical regular file`);
  if (sha256File(filePath) !== checksum) throw new Error(`${name} SHA differs`);
  if (withSize) {
    const size = pin.sizeBytes;
    if (
      typeof size !== "number" ||
      !Number.isSafeInteger(size) ||
      size < 0 ||
      size !== fs.statSync(filePath).size
    )
      throw new Error(`${name} size differs`);
    return { path: filePath, sha256: checksum, size };
  }
  return { path: filePath, sha256: checksum };
}
export function readCatalogChromeInputs(captureManifestPath: string, conditionPlanPath: string) {
  const manifestPath = fs.realpathSync(captureManifestPath);
  const planPath = fs.realpathSync(conditionPlanPath);
  const manifestSha256 = sha256File(manifestPath);
  const planSha256 = sha256File(planPath);
  const plan = assertCatalogStage90ConditionPlan(
    JSON.parse(fs.readFileSync(planPath, "utf8")) as JsonValue,
  );
  const manifest = jsonRecord(
    JSON.parse(fs.readFileSync(manifestPath, "utf8")) as JsonValue,
    "capture manifest",
  );
  assertCatalogManifestBinaryProof(manifest);
  if (
    manifest.profile !== "catalog-stage90-captures" ||
    manifest.acceptance !== false ||
    manifest.planPath !== planPath ||
    manifest.planSha256 !== planSha256 ||
    manifest.catalogPath !== plan.catalogPath ||
    manifest.catalogSha256 !== plan.catalogSha256
  )
    throw new Error("catalog Chrome capture manifest/plan binding differs");
  return {
    manifest,
    manifestPath,
    manifestSha256,
    plan,
    planPath,
    planSha256,
  };
}
export function jsonRecord(value: JsonValue, name: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`invalid ${name}`);
  return value;
}
export function jsonText(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}

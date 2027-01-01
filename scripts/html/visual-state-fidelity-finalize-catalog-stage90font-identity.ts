import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { assertCatalogManifestBinaryProof } from "./catalog-capture-binary";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import {
  assertCatalogStage90ConditionPlan,
  type CatalogStage90ConditionPlan,
} from "./stage-score-suite";
import { jsonRecord } from "./visual-state-fidelity-chrome-font-identity-request";
import { finalizeFontIdentityCondition } from "./visual-state-fidelity-finalize-font-identity-condition";
import {
  readVerifiedFontRequest,
  verifyFontIdentityResponse,
} from "./visual-state-fidelity-font-identity-response";
import { absolutePath, jsonArray, jsonText } from "./visual-state-fidelity-observation-manifest";
export function finalizeCatalogStage90FontIdentity(
  captureManifestPath: string,
  conditionPlanPath: string,
  responsePath: string,
  outputManifestPath: string,
): JsonValue {
  const plan = assertCatalogStage90ConditionPlan(
    JSON.parse(fs.readFileSync(conditionPlanPath, "utf8")) as JsonValue,
  );
  return finalizeCatalogFontIdentity(
    captureManifestPath,
    conditionPlanPath,
    responsePath,
    outputManifestPath,
    plan,
    "catalog-stage90-captures",
  );
}
export function finalizeCatalogFontIdentity(
  captureManifestPath: string,
  conditionPlanPath: string,
  responsePath: string,
  outputManifestPath: string,
  plan: CatalogStage90ConditionPlan,
  profile: "catalog-stage90-captures" | "catalog-stage90-diagnostic-captures",
): JsonValue {
  const captureManifest = jsonRecord(
    JSON.parse(fs.readFileSync(captureManifestPath, "utf8")) as JsonValue,
    "catalog capture manifest",
  );
  assertCatalogManifestBinaryProof(captureManifest);
  if (
    captureManifest.profile !== profile ||
    captureManifest.threshold !== 90 ||
    captureManifest.acceptance !== false ||
    captureManifest.planPath !== path.resolve(conditionPlanPath) ||
    captureManifest.planSha256 !== sha256File(conditionPlanPath)
  )
    throw new Error("Catalog capture manifest does not match the stage90 plan");
  const requestRef = jsonRecord(captureManifest.fontIdentityRequest, "font request ref");
  const binaryRef = jsonRecord(captureManifest.fontIdentityProbeBinary, "font probe binary ref");
  const binaryPath = absolutePath(binaryRef.path, "font probe binary path");
  const binarySha256 = jsonText(binaryRef.sha256, "font probe binary SHA");
  if (
    captureManifest.binaryPath !== binaryPath ||
    captureManifest.binarySha256 !== binarySha256 ||
    sha256File(binaryPath) !== binarySha256
  )
    throw new Error("Chrome font identity probe binary differs from the capture manifest");
  const request = readVerifiedFontRequest(
    requestRef,
    plan.conditions.map((row) => row.conditionId),
  );
  const responseBytes = fs.readFileSync(responsePath);
  const responseSha256 = createHash("sha256").update(responseBytes).digest("hex");
  const response = verifyFontIdentityResponse(
    JSON.parse(responseBytes.toString("utf8")) as JsonValue,
    responseSha256,
    requestRef,
    plan.conditions.map((row) => row.conditionId),
  );
  const conditions = jsonArray(captureManifest.conditions, "catalog capture conditions");
  if (conditions.length !== plan.conditions.length)
    throw new Error("catalog capture manifest condition count differs from the plan");
  const responseRef = {
    path: path.resolve(responsePath),
    sha256: responseSha256,
    sizeBytes: responseBytes.length,
  };
  const finalized = conditions.map((value, index) => {
    const tuple = plan.conditions[index];
    const requestCapture = request.captures[index];
    const responseCapture = response.captures[index];
    if (!tuple || !requestCapture || !responseCapture)
      throw new Error(`Chrome font identity row is missing at index ${index}`);
    const row = jsonRecord(value, "catalog capture condition");
    if (row.binarySha256 !== binarySha256)
      throw new Error(
        `Catalog condition binary differs from the probe binary: ${tuple.conditionId}`,
      );
    return finalizeFontIdentityCondition(
      row,
      tuple,
      requestCapture,
      responseCapture,
      requestRef,
      responseRef,
    );
  });
  if (
    sha256File(binaryPath) !== binarySha256 ||
    sha256File(jsonText(requestRef.path, "font request path")) !==
      jsonText(requestRef.sha256, "request SHA") ||
    sha256File(responseRef.path) !== responseRef.sha256
  )
    throw new Error("Chrome font identity evidence changed during finalization");
  const manifest = {
    ...captureManifest,
    fontIdentityProbe: {
      request: requestRef,
      response: responseRef,
      binary: binaryRef,
      inventoryMethod: response.inventoryMethod,
      inventoryLimit: response.inventoryLimit,
    },
    conditions: finalized,
  };
  fs.writeFileSync(outputManifestPath, `${JSON.stringify(manifest, null, 2)}\n`, { flag: "wx" });
  return manifest as unknown as JsonValue;
}
export function isCapturedCondition(value: JsonValue): boolean {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    value.status === "captured"
  );
}

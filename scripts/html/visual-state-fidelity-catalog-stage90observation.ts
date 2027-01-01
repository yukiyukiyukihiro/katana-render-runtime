import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import {
  CATALOG_CAPTURE_SCHEMA,
  type CatalogBinaryProofRef,
  type CatalogCurrentBuild,
} from "./catalog-capture-binary";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import {
  createChromeFontIdentityRequest,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
import type { CatalogStage90Capture } from "./visual-state-fidelity-run-input";
export function writeCatalogStage90Observation(
  capture: CatalogStage90Capture,
  binary: string,
  planPath: string,
  outputDirectory: string,
  binaryProof: CatalogBinaryProofRef,
  currentBuild: CatalogCurrentBuild,
  profile: "catalog-stage90-captures" | "catalog-stage90-diagnostic-captures",
): {
  captureManifestPath: string;
  conditionsWithRequest: JsonValue[];
  requestPath: string;
  responsePath: string;
} {
  const {
    catalogSha256,
    binarySha256,
    producerContext,
    plan,
    conditions,
    fontIdentityCaptures,
    producerContextAfter,
    chromeRuntimeVersion,
  } = capture;
  const request = createChromeFontIdentityRequest(
    fontIdentityCaptures,
    plan.conditions.map((condition) => condition.conditionId),
  );
  const requestPath = path.join(outputDirectory, "chrome-font-identity-request.json");
  const requestBytes = Buffer.from(`${JSON.stringify(request, null, 2)}\n`);
  fs.writeFileSync(requestPath, requestBytes, { flag: "wx" });
  const requestRef = {
    path: path.resolve(requestPath),
    sha256: createHash("sha256").update(requestBytes).digest("hex"),
    sizeBytes: requestBytes.length,
  };
  const conditionsWithRequest = conditions.map((condition, index) => {
    const row = jsonRecord(condition, "catalog condition capture");
    const requestCondition = request.captures[index];
    if (!requestCondition) throw new Error("Chrome font identity request row is missing");
    return {
      ...row,
      fontIdentityRequestConditionId: requestCondition.conditionId,
      fontIdentityRequestPath: requestRef.path,
      fontIdentityRequestSha256: requestRef.sha256,
      fontIdentityRequestSizeBytes: requestRef.sizeBytes,
    } as unknown as JsonValue;
  });
  const manifest = {
    schema: CATALOG_CAPTURE_SCHEMA,
    profile,
    threshold: 90 as const,
    acceptance: false as const,
    catalogPath: path.resolve("tests/fixtures/html/feature-catalog.json"),
    catalogSha256,
    planPath: path.resolve(planPath),
    planSha256: sha256File(planPath),
    binaryPath: path.resolve(binary),
    binarySha256,
    binaryProof,
    currentBuild,
    producerContext,
    producerContextAfter,
    chromeRuntimeVersion,
    fontIdentityRequest: requestRef,
    fontIdentityProbeBinary: { path: path.resolve(binary), sha256: binarySha256 },
    conditions: conditionsWithRequest,
  };
  const captureManifestPath = path.join(
    outputDirectory,
    profile === "catalog-stage90-captures"
      ? "catalog-stage90-capture-observation.json"
      : "catalog-stage90-diagnostic-capture-observation.json",
  );
  fs.writeFileSync(captureManifestPath, `${JSON.stringify(manifest, null, 2)}\n`, { flag: "wx" });
  const responsePath = path.join(outputDirectory, "chrome-font-identity-response.json");
  return { captureManifestPath, conditionsWithRequest, requestPath, responsePath };
}
export function runChromeFontIdentityProbe(
  binary: string,
  requestPath: string,
  responsePath: string,
  outputDirectory: string,
): void {
  const absoluteBinary = path.resolve(binary);
  const absoluteRequest = path.resolve(requestPath);
  const absoluteResponse = path.resolve(responsePath);
  if (fs.existsSync(absoluteResponse))
    throw new Error("Chrome font identity probe output already exists");
  const args = [
    "--ignored",
    "--exact",
    "markdown::chrome_font_identity_probe_tests::chrome_font_identity_probe_cli",
    "--nocapture",
  ];
  fs.writeFileSync(
    path.join(outputDirectory, "chrome-font-identity-probe-command.json"),
    `${JSON.stringify({ binary: absoluteBinary, args, request: absoluteRequest, response: absoluteResponse }, null, 2)}\n`,
    { flag: "wx" },
  );
  const result = spawnSync(absoluteBinary, args, {
    env: {
      ...process.env,
      KRR_CHROME_FONT_IDENTITY_REQUEST: absoluteRequest,
      KRR_CHROME_FONT_IDENTITY_OUTPUT: absoluteResponse,
    },
    encoding: "buffer",
  });
  fs.writeFileSync(
    path.join(outputDirectory, "chrome-font-identity-probe.stdout.raw"),
    result.stdout ?? Buffer.alloc(0),
    { flag: "wx" },
  );
  fs.writeFileSync(
    path.join(outputDirectory, "chrome-font-identity-probe.stderr.raw"),
    result.stderr ?? Buffer.alloc(0),
    { flag: "wx" },
  );
  fs.writeFileSync(
    path.join(outputDirectory, "chrome-font-identity-probe-exit.json"),
    `${JSON.stringify({ status: result.status, signal: result.signal, error: result.error?.message ?? null }, null, 2)}\n`,
    { flag: "wx" },
  );
  if (result.error)
    throw new Error(`Chrome font identity probe could not start: ${result.error.message}`);
  if (result.status !== 0)
    throw new Error(`Chrome font identity probe exited unsuccessfully: ${String(result.status)}`);
}
export function jsonNumber(value: JsonValue | undefined, label: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error(`${label} is invalid`);
  return value;
}

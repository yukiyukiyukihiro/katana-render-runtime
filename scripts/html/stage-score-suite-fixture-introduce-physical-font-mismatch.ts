import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import type { JsonObject } from "./stage-score-suite-fixture-navigation-link-fixtures";
import type { rawCaptureFixture } from "./stage-score-suite-fixture-raw-capture";
import {
  objectConditions,
  requiredString,
} from "./stage-score-suite-fixture-raw-capture-condition";
export function reuseContext(fixture: ReturnType<typeof rawCaptureFixture>) {
  const manifest = fixture.manifest;
  const binaryPath = requiredString(manifest.binaryPath, "fixture binary path");
  const binarySha256 = requiredString(manifest.binarySha256, "fixture binary SHA");
  return {
    planPath: fixture.planPath,
    binaryPath,
    chromeExecutablePath: binaryPath,
    chromeExecutableSha256: binarySha256,
    chromeRuntimeVersion: "chrome-test-runtime/1",
    producerContext: fixture.producerContext,
  };
}
export interface FontIdentityFixturePaths {
  manifestPath: string;
  requestPath: string;
  responsePath: string;
}
export function introducePhysicalFontMismatch(
  fixture: ReturnType<typeof rawCaptureFixture>,
  paths: FontIdentityFixturePaths,
): void {
  const first = objectConditions(fixture.manifest)[0];
  if (!first) throw new Error("missing mismatch fixture condition");
  const alternate = path.resolve(
    "crates/katana-render-runtime/assets/test-fixtures/font-probes/recursive-latin-crsv-normal.ttf",
  );
  const receiptPath = requiredString(first.chromeReceiptPath, "Chrome receipt path");
  const receipt = readJsonObject(receiptPath);
  receipt.fontProvenance = [physicalFont(alternate)];
  writePinnedJson(receipt, receiptPath);
  first.chromeReceiptSha256 = sha256File(receiptPath);
  const response = readJsonObject(paths.responsePath);
  const responseRows = response.captures;
  if (!Array.isArray(responseRows)) throw new Error("missing font identity response rows");
  const firstResponse = responseRows[0];
  if (typeof firstResponse !== "object" || firstResponse === null || Array.isArray(firstResponse))
    throw new Error("invalid font identity response row");
  firstResponse.fontProvenance = receipt.fontProvenance;
  writePinnedJson(response, paths.responsePath);
  const responseSha256 = sha256File(paths.responsePath);
  for (const condition of objectConditions(fixture.manifest)) {
    condition.fontIdentityResponseSha256 = responseSha256;
    condition.fontIdentityResponseSizeBytes = fs.statSync(paths.responsePath).size;
  }
  const probe = requireJsonObject(fixture.manifest.fontIdentityProbe, "font identity probe");
  const responsePin = requireJsonObject(probe.response, "font response pin");
  responsePin.sha256 = responseSha256;
  responsePin.sizeBytes = fs.statSync(paths.responsePath).size;
  writePinnedManifest(fixture, paths.manifestPath);
}
export function physicalFont(filePath: string): JsonObject {
  return {
    scope: "capture",
    family: "Noto Sans",
    source: "test-fixture-font",
    filePath,
    fileSha256: sha256File(filePath),
    faceIndex: 0,
    selected: true,
    fileBytesVerified: true,
  };
}
export function readJsonObject(filePath: string): JsonObject {
  const value = JSON.parse(fs.readFileSync(filePath, "utf8")) as JsonValue;
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error("fixture JSON is not an object");
  return value;
}
export function requireJsonObject(value: JsonValue | undefined, label: string): JsonObject {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`${label} is not an object`);
  return value;
}
export function writePinnedJson(value: JsonObject, filePath: string): void {
  fs.writeFileSync(filePath, `${JSON.stringify(value)}\n`);
}
export function writePinnedManifest(
  fixture: ReturnType<typeof rawCaptureFixture>,
  manifestPath: string,
): string {
  writePinnedJson(fixture.manifest, manifestPath);
  return manifestPath;
}

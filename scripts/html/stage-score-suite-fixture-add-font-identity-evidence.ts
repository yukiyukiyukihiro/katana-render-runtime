import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { jsonResourceFiles } from "./fidelity-acceptance-cli";
import { sha256File } from "./reference-capture";
import type { assertCatalogCaptureIdentity } from "./stage-score-suite";
import {
  type FontIdentityFixturePaths,
  physicalFont,
  readJsonObject,
  requireJsonObject,
  writePinnedJson,
  writePinnedManifest,
} from "./stage-score-suite-fixture-introduce-physical-font-mismatch";
import type { JsonObject } from "./stage-score-suite-fixture-navigation-link-fixtures";
import { captureForCondition, rawCaptureFixture } from "./stage-score-suite-fixture-raw-capture";
import {
  objectConditions,
  requiredString,
} from "./stage-score-suite-fixture-raw-capture-condition";
export function addFontIdentityEvidence(
  fixture: ReturnType<typeof rawCaptureFixture>,
): FontIdentityFixturePaths {
  const capturesById = new Map(
    objectConditions(fixture.manifest).map((condition) => [condition.conditionId, condition]),
  );
  fixture.manifest.conditions = objectConditions(fixture.plan).map((condition) => {
    const capture = capturesById.get(condition.conditionId);
    if (!capture) throw new Error("missing planned font fixture condition");
    return capture;
  });
  const directory = path.dirname(fixture.planPath);
  const requestPath = path.join(directory, "font-request.json");
  const responsePath = path.join(directory, "font-response.json");
  const requestRows: JsonObject[] = [];
  const responseRows: JsonObject[] = [];
  const fontPath = path.resolve("crates/katana-render-runtime/assets/fonts/NotoSans-Regular.ttf");
  const font = physicalFont(fontPath);
  const selectedFont: JsonObject = {
    familyName: "Noto Sans",
    postScriptName: "NotoSans-Regular",
    glyphCount: 1,
    isCustomFont: true,
  };
  for (const condition of objectConditions(fixture.manifest)) {
    const krrPath = requiredString(condition.krrReportPath, "KRR report path");
    const krr = readJsonObject(krrPath);
    krr.fontProvenance = [font];
    writePinnedJson(krr, krrPath);
    condition.krrReportSha256 = sha256File(krrPath);
    const chromePath = requiredString(condition.chromeReceiptPath, "Chrome receipt path");
    const chrome = readJsonObject(chromePath);
    chrome.fontProvenance = [font];
    chrome.fontReadiness = { status: "loaded" };
    writePinnedJson(chrome, chromePath);
    condition.chromeReceiptSha256 = sha256File(chromePath);
    const resourceProvenance = requireJsonObject(
      chrome.resourceProvenance,
      "Chrome resource provenance",
    );
    condition.resourceProvenance = resourceProvenance;
    condition.fontIdentityObservation = {
      status: "observed",
      selectedFonts: [selectedFont],
      unknownReasons: [],
    };
    condition.fontReadiness = { status: "loaded" };
    condition.fontIdentityUnknownReasons = [];
    requestRows.push({
      conditionId: requiredString(condition.conditionId, "condition ID"),
      selectedFonts: [selectedFont],
      resourceFiles: jsonResourceFiles(resourceProvenance.requests) as unknown as JsonValue,
    });
    responseRows.push({
      conditionId: requiredString(condition.conditionId, "condition ID"),
      status: "resolved",
      fontProvenance: [font],
      unknownReasons: [],
    });
  }
  writePinnedJson(
    { schema: "krr-chrome-font-identity-request-v1", captures: requestRows },
    requestPath,
  );
  const requestSha256 = sha256File(requestPath);
  writePinnedJson(
    {
      schema: "krr-chrome-font-identity-response-v1",
      requestSha256,
      inventoryMethod: "fixture",
      inventoryLimit: "fixture physical inventory",
      captures: responseRows,
    },
    responsePath,
  );
  const responseSha256 = sha256File(responsePath);
  for (const condition of objectConditions(fixture.manifest)) {
    condition.fontIdentityRequestConditionId = requiredString(
      condition.conditionId,
      "condition ID",
    );
    condition.fontIdentityRequestPath = requestPath;
    condition.fontIdentityRequestSha256 = requestSha256;
    condition.fontIdentityRequestSizeBytes = fs.statSync(requestPath).size;
    condition.fontIdentityResponsePath = responsePath;
    condition.fontIdentityResponseSha256 = responseSha256;
    condition.fontIdentityResponseSizeBytes = fs.statSync(responsePath).size;
  }
  fixture.manifest.fontIdentityProbe = {
    request: { path: requestPath, sha256: requestSha256, sizeBytes: fs.statSync(requestPath).size },
    response: {
      path: responsePath,
      sha256: responseSha256,
      sizeBytes: fs.statSync(responsePath).size,
    },
    binary: { path: fs.realpathSync(process.execPath), sha256: sha256File(process.execPath) },
  };
  const manifestPath = path.join(directory, "capture-manifest.json");
  writePinnedManifest(fixture, manifestPath);
  return { manifestPath, requestPath, responsePath };
}
export const identityMutations: ReadonlyArray<readonly [string, (capture: JsonObject) => void]> = [
  ["missing selector", (capture: JsonObject) => delete capture.targetSelector],
  ["different selector", (capture: JsonObject) => (capture.targetSelector = ".other")],
  ["different viewport", (capture: JsonObject) => (capture.viewport = { width: 1 })],
  ["different source", (capture: JsonObject) => (capture.sourceSha256 = "0".repeat(64))],
  ["different binary", (capture: JsonObject) => (capture.binarySha256 = "0".repeat(64))],
];
export function identityFixture(): {
  fixture: ReturnType<typeof rawCaptureFixture>;
  condition: Parameters<typeof assertCatalogCaptureIdentity>[0];
  capture: JsonObject;
} {
  const fixture = rawCaptureFixture();
  const conditionValue = objectConditions(fixture.plan).find(
    (value: JsonObject) => value.targetSelector !== undefined,
  );
  const condition = conditionValue as unknown as Parameters<typeof assertCatalogCaptureIdentity>[0];
  if (!condition || !conditionValue) {
    fixture.cleanup();
    throw new Error("missing raw fixture row");
  }
  return { fixture, condition, capture: captureForCondition(fixture, conditionValue) };
}

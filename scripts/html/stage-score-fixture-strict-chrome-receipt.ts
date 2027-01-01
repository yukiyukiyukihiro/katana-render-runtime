import fs from "node:fs";
import path from "node:path";
import { sha256File } from "./reference-capture";
export function strictChromeReceiptFixture() {
  const directory = fs.mkdtempSync(path.resolve("tmp/coretext-chrome-receipt-"));
  const fontPath = path.join(directory, "font.bin");
  const capturePath = path.join(directory, "capture.png");
  fs.writeFileSync(fontPath, "font bytes");
  fs.writeFileSync(capturePath, "capture bytes");
  const canonicalFontPath = fs.realpathSync(fontPath);
  const receiptPath = path.join(directory, "receipt.json");
  const receipt = {
    schema: "krr-html84-chrome-condition-v1",
    status: "observed",
    conditionId: "fixture/1280x900@1",
    caseId: "fixture",
    boundaryState: "initial",
    operationKind: "load",
    sourceSha256: "a".repeat(64),
    binarySha256: "b".repeat(64),
    viewport: { width: 1280, height: 900, scale: 1 },
    browserExecutablePath: process.execPath,
    browserExecutableSha256: sha256File(process.execPath),
    capturePath,
    captureSha256: sha256File(capturePath),
    fontReadiness: { status: "loaded" },
    state: { ready: true },
    boundary: { state: "initial" },
    resourceProvenance: { inventoryComplete: true, requests: [] },
    fontProvenance: [
      {
        scope: "capture",
        family: "Fixture Sans",
        source: "system",
        filePath: canonicalFontPath,
        fileSha256: sha256File(fontPath),
        faceIndex: 0,
        selectedNodeId: null,
        selected: true,
        fileBytesVerified: true,
        coreTextDescriptor: {
          urlPath: canonicalFontPath,
          postScriptName: "Fixture-Regular",
          variationAxes: [
            { identifier: 2_003_265_652, minimumValue: 100, maximumValue: 900, defaultValue: 400 },
          ],
          variationCoordinates: [{ identifier: 2_003_265_652, value: 400 }],
        },
      },
    ],
  };
  fs.writeFileSync(receiptPath, JSON.stringify(receipt));
  return {
    directory,
    receiptPath,
    receipt,
    expected: {
      conditionId: "fixture/1280x900@1",
      caseId: "fixture",
      state: "initial",
      operationKind: "load",
      viewport: { width: 1280, height: 900, scale: 1 },
      sourceSha256: "a".repeat(64),
      binarySha256: "b".repeat(64),
    },
  };
}
export function strictPerformance() {
  return {
    environment: "test",
    conditionId: "strict",
    phases: ["cold", "warm", "re-display", "full-Y", "post-operation"].map((name) => ({
      name,
      observedMs: 1,
      baselineMs: 1,
      observedMemoryBytes: 1,
      baselineMemoryBytes: 1,
      measurementPairs: 1,
    })),
  };
}

import fs from "node:fs";
import path from "node:path";
import type { readKrrDynamicCapture } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export function strictCatalogCaptureReport(input: {
  directory: string;
  fixture: string;
  caseId: string;
  boundaryState: string;
  operationKind: string;
  targetSelector: string;
  state: JsonValue;
  operationEvidence: Record<string, JsonValue>;
}): { report: Record<string, JsonValue>; expected: Parameters<typeof readKrrDynamicCapture>[1] } {
  const sourceSha256 = sha256File(input.fixture);
  const capturePath = path.join(input.directory, "main-capture.png");
  const fontPath = path.join(input.directory, "fixture-font.bin");
  fs.writeFileSync(capturePath, "independent unit capture");
  fs.writeFileSync(fontPath, "actual unit font bytes");
  const report: Record<string, JsonValue> = {
    schema: "krr-html84-raw-condition-v1",
    status: "observed",
    conditionId: `${input.caseId}/${input.boundaryState}/1280x900@1`,
    caseId: input.caseId,
    boundaryState: input.boundaryState,
    operationKind: input.operationKind,
    executionNonce: "strict-operation-nonce",
    htmlSha256: sourceSha256,
    binarySha256: "b".repeat(64),
    capturePath,
    captureSha256: sha256File(capturePath),
    viewport: { width: 1280, height: 900, scale: 1 },
    state: input.state,
    geometry: [{ nodeId: 1, x: 1, y: 1, width: 10, height: 10 }],
    operationEvidence: input.operationEvidence,
    frame: { generation: 1, contentHeight: 900, scrollY: 0 },
    targetVisible: true,
    resourceProvenance: {
      inventoryComplete: true,
      requests: [
        {
          url: `file://${input.fixture}`,
          bodyPath: input.fixture,
          bytesSha256: sourceSha256,
          loaded: true,
        },
      ],
    },
    fontProvenance: [
      {
        family: "sans",
        scope: "capture",
        source: "system",
        filePath: fontPath,
        fileSha256: sha256File(fontPath),
        faceIndex: 0,
        selected: true,
        fileBytesVerified: true,
      },
    ],
  };
  return {
    report,
    expected: {
      conditionId: String(report.conditionId),
      caseId: input.caseId,
      state: input.boundaryState,
      operationKind: input.operationKind,
      nonce: String(report.executionNonce),
      sourceSha256,
      binarySha256: String(report.binarySha256),
      viewport: { width: 1280, height: 900, scale: 1 },
      targetSelector: input.targetSelector,
    },
  };
}

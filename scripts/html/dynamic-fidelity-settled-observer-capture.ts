import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";
export function settledObserverCapture() {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-observer-settled-"));
  const fixture = path.resolve("tests/fixtures/html/aspects/script-observers.html");
  const sourceSha256 = sha256File(fixture);
  const capturePath = path.join(directory, "capture.png");
  const reportPath = path.join(directory, "catalog-report.json");
  const fontPath = path.join(directory, "fixture-font.bin");
  const expectedLog = readExpectedState(fixture);
  fs.writeFileSync(capturePath, "independent observer capture");
  fs.writeFileSync(fontPath, "actual observer font bytes");
  const operationEvidence = {
    schema: "krr-html84-operation-evidence-v1",
    kind: "script-await-mutation-delivery",
    sourceSha256Before: sourceSha256,
    sourceSha256After: sourceSha256,
    preFrame: { generation: 1, contentHeight: 900, scrollY: 0 },
    postFrame: { generation: 1, contentHeight: 900, scrollY: 0 },
    target: { selector: "#state", nodeId: 2, visible: true },
    state: { before: expectedLog, after: expectedLog },
    steps: [
      {
        kind: "session-load-settled-observer-state",
        stateBefore: expectedLog,
        stateAfter: expectedLog,
      },
    ],
    delivery: "session-load-settled",
    status: "observed",
  };
  const report = {
    schema: "krr-html84-raw-condition-v1",
    status: "observed",
    conditionId: "observers/expected-state/1280x900@1",
    caseId: "observers",
    boundaryState: "expected-state",
    operationKind: "script-await-mutation-delivery",
    executionNonce: "observer-settled-nonce",
    htmlSha256: sourceSha256,
    binarySha256: "b".repeat(64),
    capturePath,
    captureSha256: sha256File(capturePath),
    viewport: { width: 1280, height: 900, scale: 1 },
    state: expectedLog,
    geometry: [{ nodeId: 2, x: 1, y: 1, width: 10, height: 10 }],
    operationEvidence,
    frame: { generation: 1, contentHeight: 900, scrollY: 0 },
    targetVisible: true,
    resourceProvenance: {
      inventoryComplete: true,
      requests: [
        {
          url: `file://${fixture}`,
          bodyPath: fixture,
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

  return { directory, sourceSha256, reportPath, expectedLog, operationEvidence, report };
}

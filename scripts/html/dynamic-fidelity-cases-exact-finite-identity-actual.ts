import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import { withDynamicFixture } from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import { sha256File } from "./reference-capture";
export function registerExactFiniteIdentityActual(): void {
  test("requires exact finite identity, actual operation, frame, PNG and resource/font byte evidence", async () => {
    await withDynamicFixture((fixture, directory) => {
      const capturePath = path.join(directory, "capture.png");
      const reportPath = path.join(directory, "catalog-report.json");
      fs.writeFileSync(capturePath, "independent unit artifact");
      const fontPath = path.join(directory, "fixture-font.bin");
      fs.writeFileSync(fontPath, "actual unit fixture font bytes");
      const sha = (file: string): string => sha256File(file);
      const sha256 = sha;
      const sourceSha256 = sha256(fixture);
      const report = {
        schema: "krr-html84-raw-condition-v1",
        status: "observed",
        conditionId: "dynamic-dom/expected-state/1280x900@1",
        caseId: "dynamic-dom",
        boundaryState: "expected-state",
        operationKind: "script-load-observe",
        executionNonce: "catalog-nonce",
        htmlSha256: sourceSha256,
        binarySha256: "b".repeat(64),
        capturePath,
        captureSha256: sha256(capturePath),
        viewport: { width: 1280, height: 900, scale: 1 },
        state: { ready: true },
        geometry: [{ nodeId: 1, x: 1, y: 1, width: 10, height: 10 }],
        operationEvidence: {
          schema: "krr-html84-operation-evidence-v1",
          kind: "script-load-observe",
          delivery: "session-load",
          sourceSha256Before: sourceSha256,
          sourceSha256After: sourceSha256,
          preFrame: { generation: 1, scrollY: 0 },
          postFrame: { generation: 1, scrollY: 0 },
          target: { selector: "#state", nodeId: 1, visible: true },
          state: { before: { ready: true }, after: { ready: true } },
        },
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
            scope: "node",
            source: "system",
            filePath: fontPath,
            fileSha256: sha(fontPath),
            faceIndex: 0,
            selectedNodeId: 1,
            selected: true,
            fileBytesVerified: true,
          },
        ],
      };
      fs.writeFileSync(reportPath, JSON.stringify(report));
      const expected = {
        conditionId: report.conditionId,
        caseId: report.caseId,
        state: report.boundaryState,
        operationKind: report.operationKind,
        nonce: report.executionNonce,
        sourceSha256,
        binarySha256: report.binarySha256,
        viewport: report.viewport,
        targetSelector: "#state",
      };
      expect(readKrrDynamicCapture(reportPath, expected).stateValue).toEqual({ ready: true });
      for (const mutation of [
        { conditionId: "other" },
        { operationEvidence: { kind: report.operationKind, executed: true } },
        { frame: { generation: 0, contentHeight: 900, scrollY: 0 } },
        { fontProvenance: [] },
        {
          fontProvenance: [{ ...(report.fontProvenance[0] ?? {}), faceIndex: undefined }],
        },
        { fontProvenance: [{ ...(report.fontProvenance[0] ?? {}), faceIndex: -1 }] },
        { fontProvenance: [{ ...(report.fontProvenance[0] ?? {}), faceIndex: 0.5 }] },
        { resourceProvenance: { inventoryComplete: false, requests: [] } },
        { targetVisible: false },
      ]) {
        fs.writeFileSync(reportPath, JSON.stringify({ ...report, ...mutation }));
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }

      const unknownReason = "The runtime does not expose mutation delivery provenance";
      const unknown = {
        ...report,
        status: "unknown",
        unknownReason,
        targetVisible: false,
        geometry: [],
        operationEvidence: {
          schema: "krr-html84-operation-evidence-v1",
          kind: report.operationKind,
          status: "unknown",
          reason: unknownReason,
        },
        resourceProvenance: { inventoryComplete: false, requests: [] },
        fontProvenance: [],
      };
      fs.writeFileSync(reportPath, JSON.stringify(unknown));
      const observedUnknown = readKrrDynamicCapture(reportPath, expected);
      expect(observedUnknown.status).toBe("unknown");
      if (observedUnknown.status === "unknown") {
        expect(observedUnknown.unknownReason).toBe(unknownReason);
        expect(observedUnknown.geometry).toEqual([]);
        expect(observedUnknown.targetVisible).toBe(false);
        expect(observedUnknown.resourceProvenance).toEqual({
          inventoryComplete: false,
          requests: [],
        });
        expect(observedUnknown.fontProvenance).toEqual([]);
      }
      for (const mutation of [
        { unknownReason: "" },
        { operationEvidence: { ...unknown.operationEvidence, reason: "different" } },
        { htmlSha256: "e".repeat(64) },
      ]) {
        fs.writeFileSync(reportPath, JSON.stringify({ ...unknown, ...mutation }));
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
    });
  });
}

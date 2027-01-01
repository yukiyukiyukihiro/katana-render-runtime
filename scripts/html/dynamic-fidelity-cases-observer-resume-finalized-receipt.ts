import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { buildJoinedStaticFontTrace } from "./chromium-font-test-support";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { createCatalogStage90ConditionPlan } from "./stage-score-suite";
import { filterObserverReusableConditions } from "./visual-state-fidelity";
export function registerObserverResumeFinalizedReceipt(): void {
  test("observer resume accepts only a finalized receipt with the same trace binding", () => {
    const directory = fs.mkdtempSync(path.resolve("tmp/catalog-observer-resume-positive-"));
    try {
      const plan = createCatalogStage90ConditionPlan();
      const tuple = plan.conditions[0];
      if (!tuple) throw new Error("catalog plan has no conditions");
      const executablePath = fs.realpathSync(process.execPath);
      const executableSha256 = sha256File(executablePath);
      const capturePath = path.join(directory, "capture.png");
      const tracePath = path.join(directory, "trace.json");
      fs.writeFileSync(capturePath, "observer capture");
      const sessionId = "observer-resume-session";
      const descriptorSha256 = "0".repeat(64);
      const trace = buildJoinedStaticFontTrace({
        sessionId,
        processId: 1,
        physicalFilePath: executablePath,
        physicalFileSha256: executableSha256,
        descriptorSha256,
        descriptorLength: 1,
        postScriptName: "Bun-Regular",
      });
      fs.writeFileSync(tracePath, JSON.stringify({ traceEvents: trace.events }));
      const traceSha256 = sha256File(tracePath);
      const binding = {
        schema: "krr-chromium-font-capture-v1",
        conditionId: tuple.conditionId,
        sourceSha256: tuple.sourceSha256,
        viewport: tuple.viewport,
        browserExecutablePath: executablePath,
        browserExecutableSha256: executableSha256,
        capturePath: fs.realpathSync(capturePath),
        captureSha256: sha256File(capturePath),
        tracePath: fs.realpathSync(tracePath),
        traceSha256,
        sessionId,
        argv: [
          executablePath,
          "--trace-startup=katana.font-observer",
          "--trace-startup-format=json",
          `--trace-startup-file=${fs.realpathSync(tracePath)}`,
          `--katana-actual-font-observer-session=${sessionId}`,
        ],
        processId: 1,
        actualExitCode: 0,
      };
      const receiptBase = {
        schema: "krr-html84-chrome-condition-v1",
        status: "observed",
        conditionId: tuple.conditionId,
        caseId: tuple.caseId,
        boundaryState: tuple.state,
        operationKind: tuple.operationKind,
        sourceSha256: tuple.sourceSha256,
        binarySha256: executableSha256,
        viewport: tuple.viewport,
        browserExecutablePath: executablePath,
        browserExecutableSha256: executableSha256,
        capturePath: fs.realpathSync(capturePath),
        captureSha256: sha256File(capturePath),
        fontReadiness: { status: "loaded" },
        state: {},
        boundary: {},
        resourceProvenance: { inventoryComplete: true, requests: [] },
        fontProvenance: [
          {
            scope: "capture",
            family: "fixture",
            source: "fixture",
            filePath: executablePath,
            fileSha256: executableSha256,
            faceIndex: 0,
            selected: true,
            fileBytesVerified: true,
          },
        ],
        traceBinding: binding,
      };
      const finalizedReceiptPath = path.join(directory, "finalized-receipt.json");
      const observationReceiptPath = path.join(directory, "observation-receipt.json");
      const observationReceipt = {
        ...receiptBase,
        status: "unknown",
        unknownReason: "fixture unknown receipt",
        fontProvenance: [],
      };
      fs.writeFileSync(finalizedReceiptPath, JSON.stringify(receiptBase));
      fs.writeFileSync(observationReceiptPath, JSON.stringify(observationReceipt));
      const finalizedRow = {
        ...tuple,
        binarySha256: executableSha256,
        chromeReceiptPath: finalizedReceiptPath,
        chromeReceiptSha256: sha256File(finalizedReceiptPath),
      } as unknown as JsonValue;
      const observationRow = {
        ...tuple,
        binarySha256: executableSha256,
        chromeReceiptPath: observationReceiptPath,
        chromeReceiptSha256: sha256File(observationReceiptPath),
      } as unknown as Record<string, JsonValue>;
      const accepted = filterObserverReusableConditions(
        plan,
        [tuple.conditionId],
        new Map([[tuple.conditionId, finalizedRow]]),
        new Map([[tuple.conditionId, observationRow]]),
        { chromeExecutablePath: executablePath, chromeExecutableSha256: executableSha256 },
      );
      expect(accepted.rejected).toEqual([]);
      expect(accepted.reusableConditionIds).toEqual([tuple.conditionId]);

      const changed = {
        ...observationReceipt,
        traceBinding: { ...binding, sessionId: "changed" },
      };
      fs.writeFileSync(observationReceiptPath, JSON.stringify(changed));
      const rejected = filterObserverReusableConditions(
        plan,
        [tuple.conditionId],
        new Map([[tuple.conditionId, finalizedRow]]),
        new Map([
          [
            tuple.conditionId,
            {
              ...observationRow,
              chromeReceiptSha256: sha256File(observationReceiptPath),
            } as unknown as JsonValue,
          ],
        ]),
        { chromeExecutablePath: executablePath, chromeExecutableSha256: executableSha256 },
      );
      expect(rejected.reusableConditionIds).toEqual([]);
      expect(rejected.rejected[0]?.reason).toBe(
        "prior Chrome receipt trace binding differs from finalized receipt",
      );
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}

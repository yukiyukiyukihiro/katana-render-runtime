import { expect, test } from "bun:test";
import fs from "node:fs";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import { expectUnknownCapturePreservesObservedEvidence } from "./dynamic-fidelity-fixture-emit-chrome-resource";
import { settledObserverCapture } from "./dynamic-fidelity-settled-observer-capture";
export function registerExactSettledObserverState(): void {
  test("accepts exact settled observer state without inventing a load transition", async () => {
    const context1 = settledObserverCapture();
    const { report, sourceSha256, reportPath, operationEvidence, expectedLog, directory } =
      context1;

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
    const writeAndRead = (value: typeof report): void => {
      fs.writeFileSync(reportPath, JSON.stringify(value));
      expect(readKrrDynamicCapture(reportPath, expected).status).toBe("observed");
    };
    try {
      expect(operationEvidence.state.before).toEqual(operationEvidence.state.after);
      writeAndRead(report);

      const transitionEvidence = {
        ...operationEvidence,
        state: { before: [], after: expectedLog },
        steps: [],
        delivery: "mutation-observer",
      };
      writeAndRead({ ...report, operationEvidence: transitionEvidence });

      for (const mutation of [
        {
          operationEvidence: {
            ...operationEvidence,
            steps: [{ ...operationEvidence.steps[0], kind: "arbitrary-settled-state" }],
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            steps: [{ ...operationEvidence.steps[0], stateBefore: ["takeRecords"] }],
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            steps: [{ ...operationEvidence.steps[0], stateAfter: ["takeRecords"] }],
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            steps: [operationEvidence.steps[0], operationEvidence.steps[0]],
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            delivery: undefined,
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            status: "unknown",
          },
        },
        {
          operationEvidence: Object.fromEntries(
            Object.entries(operationEvidence).filter(([key]) => key !== "status"),
          ),
        },
        {
          operationEvidence: {
            ...operationEvidence,
            state: { before: [], after: [] },
          },
        },
        { state: ["takeRecords"] },
        {
          operationEvidence: {
            ...operationEvidence,
            delivery: "session-load-settled",
            extra: "untyped evidence",
          },
        },
      ]) {
        fs.writeFileSync(reportPath, JSON.stringify({ ...report, ...mutation }));
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
      const unknownReason = "A separate capture proof is unavailable";
      const unknownReport = expectUnknownCapturePreservesObservedEvidence({
        reportPath,
        report,
        expected,
        operationEvidence,
        operationKind: "script-await-mutation-delivery",
        unknownReason,
      });

      fs.writeFileSync(
        reportPath,
        JSON.stringify({
          ...unknownReport,
          observedOperationEvidence: {
            ...operationEvidence,
            steps: [
              {
                ...operationEvidence.steps[0],
                stateAfter: ["takeRecords"],
              },
            ],
          },
        }),
      );
      expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();

      fs.writeFileSync(
        reportPath,
        JSON.stringify({
          ...report,
          operationEvidence: { ...operationEvidence, delivery: undefined },
        }),
      );
      expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}

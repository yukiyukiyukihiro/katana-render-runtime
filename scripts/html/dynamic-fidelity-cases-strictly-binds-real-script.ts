import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import {
  expectUnknownCapturePreservesObservedEvidence,
  invalidOperationStatusEvidence,
} from "./dynamic-fidelity-fixture-emit-chrome-resource";
import { scriptRealEventsEvidence } from "./dynamic-fidelity-fixture-script-real-events-evidence";
import { strictCatalogCaptureReport } from "./dynamic-fidelity-fixture-strict-catalog-capture-report";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
export function registerStrictlyBindsRealScript(): void {
  test("strictly binds real script events to nine ordered input dispatches", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-real-events-"));
    const fixture = path.resolve("tests/fixtures/html/aspects/script-events.html");
    const reportPath = path.join(directory, "catalog-report.json");
    const expectedState = readExpectedState(fixture);
    const { initial, evidence: operationEvidence } = scriptRealEventsEvidence(
      fixture,
      expectedState,
      false,
    );
    const { report, expected } = strictCatalogCaptureReport({
      directory,
      fixture,
      caseId: "events",
      boundaryState: "expected-state",
      operationKind: "script-real-events",
      targetSelector: "#field",
      state: expectedState,
      operationEvidence,
    });
    const writeAndRead = (value: Record<string, JsonValue>): void => {
      fs.writeFileSync(reportPath, JSON.stringify(value));
      expect(readKrrDynamicCapture(reportPath, expected).status).toBe("observed");
    };
    const eventRecords = operationEvidence.events as Record<string, JsonValue>[];
    const stepRecords = operationEvidence.steps as Record<string, JsonValue>[];
    const eventAt = (index: number): Record<string, JsonValue> => {
      const event = eventRecords[index];
      if (event === undefined) throw new Error(`missing event fixture at ${index}`);
      return event;
    };
    const stepAt = (index: number): Record<string, JsonValue> => {
      const step = stepRecords[index];
      if (step === undefined) throw new Error(`missing step fixture at ${index}`);
      return step;
    };
    try {
      writeAndRead(report);
      const unknownReason = "The independent resource inventory is incomplete";
      const unknownReport = expectUnknownCapturePreservesObservedEvidence({
        reportPath,
        report: {
          ...report,
          resourceProvenance: { inventoryComplete: false, requests: [] },
          fontProvenance: [],
        },
        expected,
        operationEvidence,
        operationKind: "script-real-events",
        unknownReason,
      });

      fs.writeFileSync(
        reportPath,
        JSON.stringify({
          ...unknownReport,
          observedOperationEvidence: {
            ...operationEvidence,
            events: eventRecords.map((event) =>
              event.type === "keydown" ? { ...event, targetNodeId: 99 } : event,
            ),
          },
        }),
      );
      expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();

      const invalidCases: Record<string, JsonValue>[] = [
        ...invalidOperationStatusEvidence(operationEvidence).map((invalidStatus) => ({
          operationEvidence: invalidStatus,
        })),
        ...[-1, "900", null].map((contentHeight) => ({
          operationEvidence: {
            ...operationEvidence,
            steps: stepRecords.map((step, index) =>
              index === 0
                ? {
                    ...step,
                    preFrame: { ...(step.preFrame as Record<string, JsonValue>), contentHeight },
                  }
                : step,
            ),
          },
        })),
        {
          operationEvidence: {
            ...operationEvidence,
            steps: stepRecords.map((step, index) =>
              index === 0
                ? {
                    ...step,
                    preFrame: { ...(step.preFrame as Record<string, JsonValue>), unexpected: 1 },
                  }
                : step,
            ),
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            events: [eventAt(0), eventAt(2), eventAt(1), ...eventRecords.slice(3)],
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            events: eventRecords.filter((event) => event.type !== "keyup"),
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            events: eventRecords.map((event) =>
              event.type === "keydown" ? { ...event, key: "Control" } : event,
            ),
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            events: eventRecords.map((event) =>
              event.type === "input" ? { ...event, targetNodeId: 99 } : event,
            ),
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            events: eventRecords.map((event) =>
              event.type === "submit" ? { ...event, stateAfter: initial } : event,
            ),
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            steps: [...stepRecords.slice(0, 3), stepAt(4), stepAt(3), ...stepRecords.slice(5)],
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            steps: stepRecords.map((step) =>
              step.kind === "text" ? { ...step, text: "wrong" } : step,
            ),
          },
        },
        {
          operationEvidence: {
            ...operationEvidence,
            steps: stepRecords.map((step, index) =>
              index === 0 ? { ...step, targetNodeId: 99 } : step,
            ),
          },
        },
      ];
      for (const mutation of invalidCases) {
        fs.writeFileSync(reportPath, JSON.stringify({ ...report, ...mutation }));
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}

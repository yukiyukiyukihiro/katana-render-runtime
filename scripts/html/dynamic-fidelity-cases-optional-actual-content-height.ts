import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import { scriptRealEventsEvidence } from "./dynamic-fidelity-fixture-script-real-events-evidence";
import { strictCatalogCaptureReport } from "./dynamic-fidelity-fixture-strict-catalog-capture-report";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
export function registerOptionalActualContentHeight(): void {
  test("accepts optional actual content height on every generated event pointer frame", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-event-content-height-"));
    const fixture = path.resolve("tests/fixtures/html/aspects/script-events.html");
    const reportPath = path.join(directory, "catalog-report.json");
    const expectedState = readExpectedState(fixture);
    const { evidence } = scriptRealEventsEvidence(fixture, expectedState, true);
    const { report, expected } = strictCatalogCaptureReport({
      directory,
      fixture,
      caseId: "events",
      boundaryState: "expected-state",
      operationKind: "script-real-events",
      targetSelector: "#field",
      state: expectedState,
      operationEvidence: evidence,
    });
    const steps = evidence.steps as Record<string, JsonValue>[];
    const pointerSteps = [...steps.slice(0, 3), ...steps.slice(6, 9)];
    const pointerFrames = pointerSteps.flatMap((step) => [step.preFrame, step.postFrame]);
    try {
      fs.writeFileSync(reportPath, JSON.stringify(report));
      expect(readKrrDynamicCapture(reportPath, expected).status).toBe("observed");
      expect(pointerFrames.length).toBe(12);
      for (const frame of pointerFrames) {
        if (typeof frame !== "object" || frame === null || Array.isArray(frame))
          throw new Error("Generated pointer frame is not an object");
        expect(frame.contentHeight).toBe(900);
      }
      for (const invalidHeight of [-1, "900", null]) {
        const mutatedEvidence = JSON.parse(JSON.stringify(evidence)) as Record<string, JsonValue>;
        const mutatedSteps = mutatedEvidence.steps as Record<string, JsonValue>[];
        const firstStep = mutatedSteps[0];
        if (firstStep === undefined) throw new Error("Generated trace has no pointer step");
        const firstFrame = firstStep.preFrame as Record<string, JsonValue>;
        firstFrame.contentHeight = invalidHeight;
        fs.writeFileSync(
          reportPath,
          JSON.stringify({ ...report, operationEvidence: mutatedEvidence }),
        );
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
      const extraKeyEvidence = JSON.parse(JSON.stringify(evidence)) as Record<string, JsonValue>;
      const extraKeySteps = extraKeyEvidence.steps as Record<string, JsonValue>[];
      const firstStep = extraKeySteps[0];
      if (firstStep === undefined) throw new Error("Generated trace has no pointer step");
      (firstStep.preFrame as Record<string, JsonValue>).unexpected = 1;
      fs.writeFileSync(
        reportPath,
        JSON.stringify({ ...report, operationEvidence: extraKeyEvidence }),
      );
      expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}

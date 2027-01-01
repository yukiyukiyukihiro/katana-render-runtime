import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import { strictCatalogCaptureReport } from "./dynamic-fidelity-fixture-strict-catalog-capture-report";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";
export function registerResourceStateSettledPinned(): void {
  test("accepts only resource state settled to the pinned fixture terminal value", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-resource-settled-"));
    const fixture = path.resolve("tests/fixtures/html/aspects/script-resources.html");
    const reportPath = path.join(directory, "catalog-report.json");
    const expectedState = readExpectedState(fixture);
    const sourceSha256 = sha256File(fixture);
    const operationEvidence = {
      schema: "krr-html84-operation-evidence-v1",
      kind: "script-await-resource-font",
      sourceSha256Before: sourceSha256,
      sourceSha256After: sourceSha256,
      preFrame: { generation: 1, contentHeight: 900, scrollY: 0 },
      postFrame: { generation: 1, contentHeight: 900, scrollY: 0 },
      target: { selector: "#state", nodeId: 2, visible: true },
      state: { before: expectedState, after: expectedState },
      steps: [
        {
          kind: "session-load-settled-resource-state",
          stateBefore: expectedState,
          stateAfter: expectedState,
        },
      ],
      delivery: "session-load-settled",
      status: "observed",
    };
    const { report, expected } = strictCatalogCaptureReport({
      directory,
      fixture,
      caseId: "resources",
      boundaryState: "expected-state",
      operationKind: "script-await-resource-font",
      targetSelector: "#state",
      state: expectedState,
      operationEvidence,
    });
    const write = (value: Record<string, JsonValue>): void => {
      fs.writeFileSync(reportPath, JSON.stringify(value));
    };
    try {
      write(report);
      expect(readKrrDynamicCapture(reportPath, expected).status).toBe("observed");
      const wrongBefore = JSON.parse(JSON.stringify(report)) as Record<string, JsonValue>;
      (
        (wrongBefore.operationEvidence as Record<string, JsonValue>).state as Record<
          string,
          JsonValue
        >
      ).before = {
        state: "waiting",
        fonts: "ready",
      };
      const wrongStep = JSON.parse(JSON.stringify(report)) as Record<string, JsonValue>;
      (
        (
          (wrongStep.operationEvidence as Record<string, JsonValue>).steps as Record<
            string,
            JsonValue
          >[]
        )[0] as Record<string, JsonValue>
      ).kind = "arbitrary-settled-state";
      const wrongSource = { ...report, htmlSha256: "c".repeat(64) };
      for (const malformed of [wrongBefore, wrongStep, wrongSource]) {
        write(malformed);
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
      for (const status of [undefined, "unknown"]) {
        const unobserved = JSON.parse(JSON.stringify(report)) as Record<string, JsonValue>;
        const evidence = unobserved.operationEvidence as Record<string, JsonValue>;
        if (status === undefined) delete evidence.status;
        else evidence.status = status;
        write(unobserved);
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
  test("does not allow equal fresh-load state for timer operations", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-timer-equal-state-"));
    const fixture = path.resolve("tests/fixtures/html/aspects/script-async.html");
    const reportPath = path.join(directory, "catalog-report.json");
    const state = readExpectedState(fixture);
    const sourceSha256 = sha256File(fixture);
    const operationEvidence = {
      schema: "krr-html84-operation-evidence-v1",
      kind: "script-await-timer-microtask",
      sourceSha256Before: sourceSha256,
      sourceSha256After: sourceSha256,
      preFrame: { generation: 1, contentHeight: 900, scrollY: 0 },
      postFrame: { generation: 1, contentHeight: 900, scrollY: 0 },
      target: { selector: "#state", nodeId: 2, visible: true },
      state: { before: state, after: state },
      steps: [],
      delivery: "session-load-settled",
    };
    const { report, expected } = strictCatalogCaptureReport({
      directory,
      fixture,
      caseId: "async",
      boundaryState: "expected-state",
      operationKind: "script-await-timer-microtask",
      targetSelector: "#state",
      state,
      operationEvidence,
    });
    try {
      fs.writeFileSync(reportPath, JSON.stringify(report));
      expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}

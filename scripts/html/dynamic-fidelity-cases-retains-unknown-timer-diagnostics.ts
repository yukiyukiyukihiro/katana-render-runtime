import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import { strictCatalogCaptureReport } from "./dynamic-fidelity-fixture-strict-catalog-capture-report";
import {
  invalidUnknownTimerDiagnostics,
  unknownTimerDiagnostic,
  withDynamicFixture,
} from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import { sha256File } from "./reference-capture";
export function registerRetainsUnknownTimerDiagnostics(): void {
  test("retains unknown timer diagnostics without promoting matching state", async () => {
    await withDynamicFixture(async (_fixture, directory) => {
      const fixture = path.resolve("tests/fixtures/html/aspects/script-async.html");
      const sourceSha256 = sha256File(fixture);
      const reportPath = path.join(directory, "unknown-timer-report.json");
      const diagnostic = unknownTimerDiagnostic(sourceSha256);
      const { report, expected } = strictCatalogCaptureReport({
        directory,
        fixture,
        caseId: "async",
        boundaryState: "expected-state",
        operationKind: "script-await-timer-microtask",
        targetSelector: "button",
        state: "microtask>ready>timer",
        operationEvidence: {
          schema: "krr-html84-operation-evidence-v1",
          kind: "script-await-timer-microtask",
          status: "unknown",
          reason: diagnostic.reason,
        },
      });
      report.status = "unknown";
      report.unknownReason = diagnostic.reason;
      report.diagnosticOperationEvidence = diagnostic;
      fs.writeFileSync(reportPath, JSON.stringify(report));
      const capture = readKrrDynamicCapture(reportPath, expected);
      expect(capture.status).toBe("unknown");
      if (capture.status === "unknown") {
        expect(capture.stateValue).toBe("microtask>ready>timer");
        expect(capture.diagnosticOperationEvidence).toEqual(diagnostic);
      }
      for (const invalid of invalidUnknownTimerDiagnostics(diagnostic)) {
        fs.writeFileSync(
          reportPath,
          JSON.stringify({ ...report, diagnosticOperationEvidence: invalid }),
        );
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
    });
  });
}

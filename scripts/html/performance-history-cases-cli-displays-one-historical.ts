import { expect, test } from "bun:test";
import {
  activeReference,
  type PerformanceHistory,
  type PerformanceHistoryRecord,
  parsePerformanceHistory,
} from "./performance-history";
import { performanceHistoryView } from "./performance-history-cli";
import {
  activeRecord,
  addV3Record,
  addV4Record,
  addV5Record,
  expectInvalidMemoryPolicyChanges,
  firstRecord,
  fixture,
  root,
} from "./performance-history-fixture-invalid-memory-policy-changes";
import { addV6Record, outputText, runHistoryCli } from "./performance-history-fixture-run-cli";
export function registerCliDisplaysOneHistorical(): void {
  test("rejects malformed or incomplete v3 memory policy evidence", () => {
    expectInvalidMemoryPolicyChanges(addV3Record);
  });
  test("rejects malformed or incomplete v4 memory policy evidence", () => {
    expectInvalidMemoryPolicyChanges(addV4Record);
  });
  test("accepts v5 evidence and rejects incomplete condition coverage", () => {
    const history = fixture();
    const record = addV5Record(history);
    expect(parsePerformanceHistory(history).records.at(-1)).toEqual(record);
    expectInvalidMemoryPolicyChanges(addV5Record);
  });
  test("accepts v6 evidence and rejects incomplete condition coverage", () => {
    const history = fixture();
    const record = addV6Record(history);
    expect(parsePerformanceHistory(history).records.at(-1)).toEqual(record);
    expectInvalidMemoryPolicyChanges(addV6Record);
  });
  test("rejects a reference that does not meet its recorded acceptance", () => {
    const changes: Array<(history: PerformanceHistory) => void> = [
      (history) => {
        activeRecord(history).measuredAcceptance.verifierExitCode = 1;
      },
      (history) => {
        activeRecord(history).measuredAcceptance.performanceNonregression = false;
      },
      (history) => {
        activeRecord(history).measuredAcceptance.htmlMinimumScore = 0;
      },
      (history) => {
        activeRecord(history).measuredAcceptance.outputFontIdentityEquivalence = "not-established";
      },
      (history) => {
        activeRecord(history).candidatePhaseStatistics.cold_open.maxSampleSeconds = 3;
      },
    ];
    for (const change of changes) {
      const history = fixture();
      change(history);
      expect(() => activeReference(history)).toThrow();
    }
  });
  test("retains a failed historical record without selecting it", () => {
    const history = fixture();
    const failed = structuredClone(firstRecord(history));
    failed.id = "historical-failure";
    delete failed.referenceBuild;
    failed.measuredAcceptance.verifierExitCode = 1;
    failed.measuredAcceptance.performanceNonregression = false;
    history.records.push(failed);
    expect(activeReference(parsePerformanceHistory(history)).id).toBe(
      history.activeReferenceRecordId,
    );
    history.activeReferenceRecordId = failed.id;
    expect(() => parsePerformanceHistory(history)).toThrow();
  });
  test("CLI displays one historical record without claiming current HEAD acceptance", () => {
    const history = fixture();
    const expected = activeReference(history);
    const importedView = performanceHistoryView(history, undefined);
    expect(importedView.record).toEqual(expected);
    expect(importedView.currentHeadAcceptance).toBe("not-established-by-this-historical-record");

    const result = runHistoryCli([]);
    expect(result.exitCode).toBe(0);
    const view = JSON.parse(outputText(result.stdout, "stdout")) as {
      schema: string;
      selection: string;
      historicalResult: boolean;
      currentHeadAcceptance: string;
      record: PerformanceHistoryRecord;
    };
    expect(view.schema).toBe("krr-html-performance-history-view-v1");
    expect(view.selection).toBe("active-reference");
    expect(view.historicalResult).toBe(true);
    expect(view.currentHeadAcceptance).toBe("not-established-by-this-historical-record");
    expect(view.record).toEqual(expected);
    expect(view.record.candidatePhaseStatistics).toEqual(expected.candidatePhaseStatistics);
    expect(view.record.evidence).toEqual(expected.evidence);

    const selected = runHistoryCli(["--root", root, "--record-id", expected.id]);
    expect(selected.exitCode).toBe(0);
    const selectedView = JSON.parse(outputText(selected.stdout, "stdout")) as {
      record: PerformanceHistoryRecord;
    };
    expect(selectedView.record.id).toBe(expected.id);
  });
  test("CLI rejects an unknown history record id", () => {
    const result = runHistoryCli(["--record-id", "unknown-record"]);
    expect(result.exitCode).toBe(1);
    expect(outputText(result.stdout, "stdout")).toBe("");
    expect(outputText(result.stderr, "stderr")).toContain("unknown performance history record");
  });
}

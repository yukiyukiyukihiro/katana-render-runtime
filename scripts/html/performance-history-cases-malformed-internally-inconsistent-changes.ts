import { expect, test } from "bun:test";
import {
  activeReference,
  type PerformanceHistory,
  parsePerformanceHistory,
} from "./performance-history";
import {
  activeRecord,
  addV2Record,
  addV3Record,
  addV4Record,
  expectInvalidMemoryPolicyChanges,
  firstRecord,
  fixture,
  validMemoryPolicy,
  validMemoryPolicyV3,
  validMemoryPolicyV4,
} from "./performance-history-fixture-invalid-memory-policy-changes";
export function registerMalformedInternallyInconsistentChanges(): void {
  test("selects the recorded historical reference without claiming current-source acceptance", () => {
    const history = fixture();
    const selected = activeReference(history);
    expect(selected.id).toBe(history.activeReferenceRecordId);
    expect(selected.referenceBuild).toMatchObject({
      schema: "krr-html-performance-reference-build-pins-v1",
      buildArtifactSchema: "krr-html-performance-build-artifact-v3",
    });
    expect(selected.reuseStatus).toContain(
      "current-source eligibility must be verified separately",
    );
    expect(selected.scope.candidateSamplesPerPhase).toBe(
      selected.scope.candidateConditions * selected.scope.trialsPerConditionPerPhase,
    );
  });
  test("rejects malformed or internally inconsistent history", () => {
    const changes: Array<(history: PerformanceHistory) => void> = [
      (history) => {
        history.records.push(structuredClone(firstRecord(history)));
      },
      (history) => {
        history.activeReferenceRecordId = "missing";
      },
      (history) => {
        firstRecord(history).sourceCommit = "not-a-commit";
      },
      (history) => {
        delete activeRecord(history).referenceBuild;
      },
      (history) => {
        const build = firstRecord(history).referenceBuild;
        if (!build) throw new Error("fixture active reference has no build pins");
        build.binarySha256 = "not-a-sha256";
      },
      (history) => {
        const build = firstRecord(history).referenceBuild;
        if (!build) throw new Error("fixture active reference has no build pins");
        Object.assign(build, { schema: "unknown-reference-build-schema" });
      },
      (history) => {
        firstRecord(history).evidence.summarySha256 = "0";
      },
      (history) => {
        firstRecord(history).scope.candidateSamplesPerPhase += 1;
      },
      (history) => {
        firstRecord(history).scope.candidateAndBaselineSamplesPerPhase += 1;
      },
      (history) => {
        firstRecord(history).scope.phaseRecords += 1;
      },
      (history) => {
        firstRecord(history).scope.candidateOnlyConditions += 1;
      },
      (history) => {
        firstRecord(history).candidatePhaseStatistics.cold_open.p95Seconds = -1;
      },
      (history) => {
        firstRecord(history).candidatePhaseStatistics.cold_open.p95Seconds = 2;
      },
      (history) => {
        firstRecord(history).candidatePhaseStatistics.cold_open.maxPeakRssBytes = 1.5;
      },
    ];
    for (const change of changes) {
      const history = fixture();
      change(history);
      expect(() => parsePerformanceHistory(history)).toThrow();
    }
    expect(() => parsePerformanceHistory({ ...fixture(), extra: true })).toThrow();
  });
  test("rejects memory policy evidence in a v1 history", () => {
    const history = fixture();
    const legacy = firstRecord(history);
    delete legacy.memoryPolicy;
    history.schema = "krr-html-performance-history-v1";
    history.records = [legacy];
    history.activeReferenceRecordId = legacy.id;
    expect(parsePerformanceHistory(history)).toEqual(history);

    legacy.memoryPolicy = validMemoryPolicy(legacy);
    expect(() => parsePerformanceHistory(history)).toThrow();
  });
  test("accepts v2 policy evidence alongside unchanged v1 records", () => {
    const history = fixture();
    const legacy = structuredClone(firstRecord(history));
    const v2Record = addV2Record(history);

    const parsed = parsePerformanceHistory(history);
    expect(parsed.records[0]).toEqual(legacy);
    expect(v2Record.memoryPolicy).toEqual({
      version: "html-memory-v2",
      policySha256: "a".repeat(64),
      retentionEvidenceSha256: "b".repeat(64),
      candidateConditions: v2Record.scope.candidateConditions,
      acceptedConditions: v2Record.scope.candidateConditions,
      warmupCycles: 5,
      measuredCycles: 25,
    });
    expect(activeReference(parsed).id).toBe(history.activeReferenceRecordId);
  });
  test("accepts v3 policy evidence alongside unchanged v1 and v2 records", () => {
    const history = fixture();
    const legacy = structuredClone(firstRecord(history));
    const v2Record = addV2Record(history);
    const v3Record = addV3Record(history);

    const parsed = parsePerformanceHistory(history);
    expect(parsed.records[0]).toEqual(legacy);
    expect(v2Record.memoryPolicy?.version).toBe("html-memory-v2");
    expect(v3Record.memoryPolicy).toEqual(validMemoryPolicyV3(v3Record));
    expect(activeReference(parsed).id).toBe(history.activeReferenceRecordId);
  });
  test("accepts v4 evidence alongside unchanged v1, v2, and v3 records", () => {
    const history = fixture();
    const legacy = structuredClone(firstRecord(history));
    const v2Record = addV2Record(history);
    const v3Record = addV3Record(history);
    const v4Record = addV4Record(history);
    const parsed = parsePerformanceHistory(history);
    expect(parsed.records[0]).toEqual(legacy);
    expect(v2Record.memoryPolicy?.version).toBe("html-memory-v2");
    expect(v3Record.memoryPolicy?.version).toBe("html-memory-v3");
    expect(v4Record.memoryPolicy).toEqual(validMemoryPolicyV4(v4Record));
  });
  test("rejects malformed or incomplete v2 memory policy evidence", () => {
    expectInvalidMemoryPolicyChanges(addV2Record);
  });
}

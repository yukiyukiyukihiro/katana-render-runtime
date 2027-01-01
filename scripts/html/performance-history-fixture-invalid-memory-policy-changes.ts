import { expect } from "bun:test";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  type PerformanceHistory,
  type PerformanceHistoryRecord,
  parsePerformanceHistory,
  readPerformanceHistory,
} from "./performance-history";
export const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
export function fixture(): PerformanceHistory {
  return structuredClone(readPerformanceHistory(root));
}
export function firstRecord(history: PerformanceHistory): PerformanceHistoryRecord {
  const first = history.records[0];
  if (!first) throw new Error("fixture has no records");
  return first;
}
export function activeRecord(history: PerformanceHistory): PerformanceHistoryRecord {
  const active = history.records.find((record) => record.id === history.activeReferenceRecordId);
  if (!active) throw new Error("fixture has no active record");
  return active;
}
export function validMemoryPolicy(
  record: PerformanceHistoryRecord,
): NonNullable<PerformanceHistoryRecord["memoryPolicy"]> {
  return {
    version: "html-memory-v2",
    policySha256: "a".repeat(64),
    retentionEvidenceSha256: "b".repeat(64),
    candidateConditions: record.scope.candidateConditions,
    acceptedConditions: record.scope.candidateConditions,
    warmupCycles: 5,
    measuredCycles: 25,
  };
}
export function validMemoryPolicyV3(
  record: PerformanceHistoryRecord,
): NonNullable<PerformanceHistoryRecord["memoryPolicy"]> {
  return {
    version: "html-memory-v3",
    policySha256: "c".repeat(64),
    retentionEvidenceSha256: "d".repeat(64),
    candidateConditions: record.scope.candidateConditions,
    acceptedConditions: record.scope.candidateConditions,
    warmupCycles: 5,
    measuredCycles: 25,
  };
}
export function addV2Record(history: PerformanceHistory): PerformanceHistoryRecord {
  history.schema = "krr-html-performance-history-v2";
  const record = structuredClone(firstRecord(history));
  record.id = "html-memory-v2-record";
  record.memoryPolicy = validMemoryPolicy(record);
  history.records.push(record);
  return record;
}
export function validMemoryPolicyV4(
  _record: PerformanceHistoryRecord,
): NonNullable<PerformanceHistoryRecord["memoryPolicy"]> {
  return {
    version: "html-memory-v4",
    policySha256: "e".repeat(64),
    retentionEvidenceSha256: "f".repeat(64),
    candidateConditions: 84,
    acceptedConditions: 84,
    warmupCycles: 5,
    measuredCycles: 25,
  };
}
export function addV3Record(history: PerformanceHistory): PerformanceHistoryRecord {
  history.schema = "krr-html-performance-history-v2";
  const record = structuredClone(firstRecord(history));
  record.id = "html-memory-v3-record";
  record.memoryPolicy = validMemoryPolicyV3(record);
  history.records.push(record);
  return record;
}
function invalidMemoryPolicyChanges(): Array<(record: PerformanceHistoryRecord) => void> {
  return [
    (record) => {
      if (!record.memoryPolicy) throw new Error("fixture has no memory policy");
      record.memoryPolicy.policySha256 = "invalid";
    },
    (record) => {
      if (!record.memoryPolicy) throw new Error("fixture has no memory policy");
      record.memoryPolicy.candidateConditions += 1;
    },
    (record) => {
      if (!record.memoryPolicy) throw new Error("fixture has no memory policy");
      record.memoryPolicy.acceptedConditions -= 1;
    },
    (record) => {
      if (!record.memoryPolicy) throw new Error("fixture has no memory policy");
      Object.assign(record.memoryPolicy, { warmupCycles: 4 });
    },
    (record) => {
      if (!record.memoryPolicy) throw new Error("fixture has no memory policy");
      Object.assign(record.memoryPolicy, { measuredCycles: 24 });
    },
    (record) => {
      record.measuredAcceptance.performanceNonregression = false;
    },
  ];
}
export function expectInvalidMemoryPolicyChanges(
  addRecord: (history: PerformanceHistory) => PerformanceHistoryRecord,
): void {
  for (const change of invalidMemoryPolicyChanges()) {
    const history = fixture();
    change(addRecord(history));
    expect(() => parsePerformanceHistory(history)).toThrow();
  }
}
export function addV4Record(history: PerformanceHistory): PerformanceHistoryRecord {
  history.schema = "krr-html-performance-history-v2";
  const record = structuredClone(firstRecord(history));
  record.id = "html-memory-v4-record";
  record.memoryPolicy = validMemoryPolicyV4(record);
  history.records.push(record);
  return record;
}
export function addV5Record(history: PerformanceHistory): PerformanceHistoryRecord {
  const record = addV4Record(history);
  record.id = "html-memory-v5-record";
  record.memoryPolicy = { ...validMemoryPolicyV4(record), version: "html-memory-v5" };
  return record;
}

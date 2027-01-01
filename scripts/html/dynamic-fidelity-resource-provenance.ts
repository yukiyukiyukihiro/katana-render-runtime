import fs from "node:fs";
import path from "node:path";
import { validateFontProvenance } from "./coretext-font-provenance";
import { assertOnlyKeys, isJsonRecord } from "./dynamic-fidelity-capture-krr-state";
import { assertOperationEvidence } from "./dynamic-fidelity-operation-specific-evidence";
import {
  nonNegativeNumber,
  positiveInteger,
  positiveNumber,
  requireJsonRecord,
} from "./dynamic-fidelity-stable-json";
import type { UnknownMeasurements } from "./dynamic-fidelity-unknown-diagnostic-identity";
import {
  expectedEventStateForOperation,
  expectedObserverLogForOperation,
  expectedResourceStateForOperation,
} from "./dynamic-fidelity-unknown-operation-evidence";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export function readUnknownMeasurements(
  report: Record<string, JsonValue>,
  expected: {
    caseId: string;
    state: string;
    operationKind: string;
    sourceSha256: string;
    targetSelector?: string;
  },
): UnknownMeasurements {
  if (report.targetVisible !== undefined && typeof report.targetVisible !== "boolean")
    throw new Error("Unknown report target visibility is invalid");
  const observedOperationEvidence = readUnknownObservedOperationEvidence(report, expected);
  return {
    ...(report.frame === undefined ? {} : { frame: requireUnknownFrame(report.frame) }),
    ...(report.geometry === undefined ? {} : { geometry: requireUnknownGeometry(report.geometry) }),
    ...(report.targetVisible === undefined
      ? {}
      : { targetVisible: report.targetVisible as boolean }),
    ...(report.resourceProvenance === undefined
      ? {}
      : { resourceProvenance: requireResourceProvenance(report.resourceProvenance, true) }),
    ...(report.fontProvenance === undefined
      ? {}
      : { fontProvenance: requireFontProvenance(report.fontProvenance, true) }),
    ...(observedOperationEvidence ? { observedOperationEvidence } : {}),
  };
}
function readUnknownObservedOperationEvidence(
  report: Record<string, JsonValue>,
  expected: {
    caseId: string;
    state: string;
    operationKind: string;
    sourceSha256: string;
    targetSelector?: string;
  },
): Record<string, JsonValue> | undefined {
  if (report.observedOperationEvidence === undefined) return undefined;
  const evidence = requireJsonRecord(
    report.observedOperationEvidence,
    "observed operation evidence",
  );
  assertOperationEvidence(
    expected.operationKind,
    evidence,
    expected.targetSelector,
    expected.sourceSha256,
    expectedObserverLogForOperation(expected),
    report.state,
    expectedEventStateForOperation(expected),
    expectedResourceStateForOperation(expected),
    expected.sourceSha256,
  );
  return evidence;
}
function requireUnknownFrame(value: JsonValue): {
  generation: number;
  contentHeight?: number;
  scrollY?: number;
} {
  const frame = requireJsonRecord(value, "unknown frame observation");
  assertOnlyKeys(frame, ["generation", "contentHeight", "scrollY"], "unknown frame");
  if (!positiveInteger(frame.generation)) throw new Error("Unknown frame generation is invalid");
  if (frame.contentHeight !== undefined && !positiveNumber(frame.contentHeight))
    throw new Error("Unknown frame content height is invalid");
  if (frame.scrollY !== undefined && !nonNegativeNumber(frame.scrollY))
    throw new Error("Unknown frame scroll is invalid");
  return {
    generation: frame.generation,
    ...(typeof frame.contentHeight === "number" ? { contentHeight: frame.contentHeight } : {}),
    ...(typeof frame.scrollY === "number" ? { scrollY: frame.scrollY } : {}),
  };
}
function requireUnknownGeometry(value: JsonValue): JsonValue[] {
  if (!Array.isArray(value) || !value.every(isActualGeometry))
    throw new Error("Unknown report geometry is invalid");
  return value;
}
export function requireResourceProvenance(
  value: JsonValue | undefined,
  allowIncomplete = false,
): { inventoryComplete: boolean; requests: JsonValue[] } {
  const inventory = requireJsonRecord(value, "resource provenance");
  if (
    typeof inventory.inventoryComplete !== "boolean" ||
    (!allowIncomplete && inventory.inventoryComplete !== true) ||
    !Array.isArray(inventory.requests)
  )
    throw new Error("Resource inventory is incomplete or unknown");
  const entries = inventory.requests;
  if (
    !entries.every(
      (entry) =>
        isJsonRecord(entry) &&
        typeof entry.url === "string" &&
        entry.url.length > 0 &&
        typeof entry.bodyPath === "string" &&
        path.isAbsolute(entry.bodyPath) &&
        fs.existsSync(entry.bodyPath) &&
        typeof entry.bytesSha256 === "string" &&
        /^[a-f0-9]{64}$/.test(entry.bytesSha256) &&
        entry.loaded === true &&
        sha256File(entry.bodyPath) === entry.bytesSha256,
    )
  )
    throw new Error("Resource identity or fetch outcome is unknown");
  return { inventoryComplete: inventory.inventoryComplete, requests: entries };
}
export function requireFontProvenance(
  value: JsonValue | undefined,
  allowEmpty = false,
): JsonValue[] {
  return validateFontProvenance(value, allowEmpty) as unknown as JsonValue[];
}
export function isActualGeometry(value: JsonValue): boolean {
  return (
    isJsonRecord(value) &&
    positiveInteger(value.nodeId) &&
    [value.x, value.y, value.width, value.height].every(
      (part) => typeof part === "number" && Number.isFinite(part),
    ) &&
    positiveNumber(value.width) &&
    positiveNumber(value.height)
  );
}

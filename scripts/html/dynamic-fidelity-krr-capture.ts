import fs from "node:fs";
import path from "node:path";
import {
  assertOnlyKeys,
  type DynamicViewport,
  isJsonRecord,
  type KrrDynamicCapture,
} from "./dynamic-fidelity-capture-krr-state";
import { requireSha } from "./dynamic-fidelity-navigation-link";
import { assertOperationEvidence } from "./dynamic-fidelity-operation-specific-evidence";
import {
  isActualGeometry,
  requireFontProvenance,
  requireResourceProvenance,
} from "./dynamic-fidelity-resource-provenance";
import {
  assertDynamicCaptureIdentity,
  nonNegativeNumber,
  positiveInteger,
  positiveNumber,
  requireJsonRecord,
  requireText,
  sameViewportRecord,
} from "./dynamic-fidelity-stable-json";
import { readUnknownCatalogCapture } from "./dynamic-fidelity-unknown-catalog-capture";
import {
  expectedEventStateForOperation,
  expectedObserverLogForOperation,
  expectedResourceStateForOperation,
} from "./dynamic-fidelity-unknown-operation-evidence";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
/** Reads the finite catalog wire format without weakening the legacy state-only reader. */
export function readKrrDynamicCapture(
  output: string,
  expected: {
    conditionId: string;
    caseId: string;
    state: string;
    operationKind: string;
    nonce: string;
    sourceSha256: string;
    binarySha256: string;
    viewport: DynamicViewport & { scale: number };
    targetSelector?: string;
  },
): KrrDynamicCapture {
  const parsed: JsonValue = JSON.parse(fs.readFileSync(output, "utf8"));
  if (!isJsonRecord(parsed)) throw new Error("Invalid catalog capture report");
  const report = parsed;
  assertOnlyKeys(
    report,
    [
      "schema",
      "status",
      "conditionId",
      "unknownReason",
      "observedOperationEvidence",
      "caseId",
      "boundaryState",
      "operationKind",
      "executionNonce",
      "htmlSha256",
      "binarySha256",
      "capturePath",
      "captureSha256",
      "viewport",
      "state",
      "geometry",
      "operationEvidence",
      "diagnosticOperationEvidence",
      "frame",
      "targetVisible",
      "resourceProvenance",
      "fontProvenance",
    ],
    "catalog capture report",
  );
  assertDynamicCaptureIdentity(report, expected);
  if (!sameViewportRecord(report.viewport, expected.viewport))
    throw new Error(`Catalog capture viewport mismatch: ${expected.conditionId}`);
  if (report.status === "unknown") return readUnknownCatalogCapture(report, expected);
  if (report.status !== "observed") throw new Error("Catalog capture status is not recognized");
  if (report.diagnosticOperationEvidence !== undefined)
    throw new Error("Observed report cannot contain unknown operation diagnostics");
  if (report.targetVisible !== true)
    throw new Error(`Catalog target is not observed visible: ${expected.conditionId}`);
  const evidence = requireJsonRecord(report.operationEvidence, "operation evidence");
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
  const frame = requireJsonRecord(report.frame, "frame observation");
  if (
    !positiveInteger(frame.generation) ||
    !positiveNumber(frame.contentHeight) ||
    !nonNegativeNumber(frame.scrollY)
  )
    throw new Error(`Invalid actual frame metadata: ${expected.conditionId}`);
  const capturePath = requireText(report.capturePath, "capture path");
  const resolvedCapture = path.resolve(capturePath);
  if (!fs.existsSync(resolvedCapture) || fs.lstatSync(resolvedCapture).isSymbolicLink())
    throw new Error(`Missing or indirect catalog capture: ${expected.conditionId}`);
  const captureSha256 = requireSha(report.captureSha256, "capture SHA");
  if (sha256File(resolvedCapture) !== captureSha256)
    throw new Error(`Catalog capture PNG digest mismatch: ${expected.conditionId}`);
  const resourceProvenance = requireResourceProvenance(report.resourceProvenance);
  const fontProvenance = requireFontProvenance(report.fontProvenance);
  if (report.state === undefined) throw new Error("Missing catalog observed state");
  if (
    !Array.isArray(report.geometry) ||
    report.geometry.length === 0 ||
    !report.geometry.every(isActualGeometry)
  )
    throw new Error(`Catalog target geometry is missing: ${expected.conditionId}`);
  return {
    schema: "krr-html84-raw-condition-v1",
    status: "observed",
    conditionId: expected.conditionId,
    caseId: expected.caseId,
    state: expected.state,
    operationKind: expected.operationKind,
    executionNonce: expected.nonce,
    htmlSha256: expected.sourceSha256,
    binarySha256: expected.binarySha256,
    capturePath: resolvedCapture,
    captureSha256,
    viewport: { ...expected.viewport },
    stateValue: report.state,
    operationEvidence: evidence,
    frame: {
      generation: frame.generation,
      contentHeight: frame.contentHeight,
      scrollY: frame.scrollY,
    },
    targetVisible: true,
    resourceProvenance: resourceProvenance as { inventoryComplete: true; requests: JsonValue[] },
    fontProvenance,
  };
}

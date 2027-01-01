import fs from "node:fs";
import path from "node:path";
import type { DynamicViewport, KrrDynamicCapture } from "./dynamic-fidelity-capture-krr-state";
import { requireSha } from "./dynamic-fidelity-navigation-link";
import { readUnknownMeasurements } from "./dynamic-fidelity-resource-provenance";
import { requireText } from "./dynamic-fidelity-stable-json";
import { readUnknownDiagnosticOperationEvidence } from "./dynamic-fidelity-unknown-diagnostic-identity";
import { requireUnknownOperationEvidence } from "./dynamic-fidelity-unknown-operation-evidence";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export function readUnknownCatalogCapture(
  report: Record<string, JsonValue>,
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
  const reason = requireText(report.unknownReason, "unknown reason");
  const evidence = requireUnknownOperationEvidence(report, expected, reason);
  const diagnostic = readUnknownDiagnosticOperationEvidence(report, expected);
  const measurements = readUnknownMeasurements(report, expected);
  const capture = readOptionalCapture(report, expected.conditionId);
  const stateValue = report.state;
  return {
    schema: "krr-html84-raw-condition-v1",
    status: "unknown",
    conditionId: expected.conditionId,
    caseId: expected.caseId,
    state: expected.state,
    operationKind: expected.operationKind,
    executionNonce: expected.nonce,
    htmlSha256: expected.sourceSha256,
    binarySha256: expected.binarySha256,
    viewport: { ...expected.viewport },
    operationEvidence: evidence,
    ...(diagnostic ? { diagnosticOperationEvidence: diagnostic } : {}),
    ...measurements,
    unknownReason: reason,
    ...(stateValue === undefined ? {} : { stateValue }),
    ...(capture ?? {}),
  };
}
function readOptionalCapture(
  report: Record<string, JsonValue>,
  conditionId: string,
): { capturePath?: string; captureSha256?: string } {
  const hasCapturePath = typeof report.capturePath === "string";
  const hasCaptureSha = typeof report.captureSha256 === "string";
  if (hasCapturePath !== hasCaptureSha)
    throw new Error("Unknown report capture identity is partial");
  if (!hasCapturePath || !hasCaptureSha) return {};
  return verifyCaptureArtifact(
    report.capturePath as string,
    report.captureSha256 as string,
    conditionId,
  );
}
function verifyCaptureArtifact(
  capturePath: string,
  captureSha: string,
  conditionId: string,
): { capturePath: string; captureSha256: string } {
  const resolvedCapture = path.resolve(capturePath);
  if (!fs.existsSync(resolvedCapture) || fs.lstatSync(resolvedCapture).isSymbolicLink())
    throw new Error(`Missing or indirect catalog capture: ${conditionId}`);
  const captureSha256 = requireSha(captureSha, "capture SHA");
  if (sha256File(resolvedCapture) !== captureSha256)
    throw new Error(`Catalog capture PNG digest mismatch: ${conditionId}`);
  return { capturePath: resolvedCapture, captureSha256 };
}

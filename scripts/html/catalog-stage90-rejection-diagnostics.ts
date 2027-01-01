import {
  CAPTURE_EXCEPTION,
  DIAGNOSTIC_MARKERS,
  type FixedReasonCategory,
  GENERIC_VERIFICATION_REJECTION,
  type JsonRecord,
  KRR_CHROME_MISMATCH,
  KRR_CHROME_MISMATCH_REASONS,
  MISSING_KRR_CAPTURE,
  OBSERVER_REJECTION_REASONS,
  REJECTED_OBSERVER,
  RESOURCE_OR_CDP_PROBLEM,
} from "./catalog-stage90-rejection-diagnostics-diagnostic-markers";
import { OBSERVER_SCALER_REJECTION_CODES } from "./chromium-font-trace";
import type { JsonValue } from "./dynamic-state";

const FONT_RECONCILIATION_REJECTION_STAGES = [
  "krr-observation-unknown",
  "font-reconciliation-request-binding",
  "font-reconciliation-resource-inventory",
  "font-reconciliation-selected-fonts",
  "font-reconciliation-probe-unresolved",
  "font-reconciliation-probe-result",
  "font-reconciliation-resource-digest",
  "font-reconciliation-provenance",
  "font-reconciliation-krr-receipt",
  "font-reconciliation-chrome-receipt",
  "font-reconciliation-state",
] as const;
export type FontReconciliationRejectionStage =
  (typeof FONT_RECONCILIATION_REJECTION_STAGES)[number];
type FailureDetail =
  | (typeof DIAGNOSTIC_MARKERS)[number][1]
  | (typeof OBSERVER_SCALER_REJECTION_CODES)[number]
  | FontReconciliationRejectionStage;
interface Diagnosis {
  conditionId: string;
  category: FixedReasonCategory;
  detail?: FailureDetail;
}
function record(value: JsonValue | undefined): JsonRecord | undefined {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as JsonRecord)
    : undefined;
}
function text(value: JsonValue | undefined): string | undefined {
  return typeof value === "string" ? value : undefined;
}
function stringItems(value: JsonValue | undefined): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string")
    : [];
}
function knownReason(reasons: readonly string[], known: ReadonlySet<string>): boolean {
  return reasons.some((reason) =>
    known.has(reason.startsWith("Error: ") ? reason.slice("Error: ".length) : reason),
  );
}
function hasKrrCapture(row: JsonRecord): boolean {
  return text(row.krrCapturePath) !== undefined && text(row.krrCaptureSha256) !== undefined;
}
function hasResourceOrCdpProblem(row: JsonRecord): boolean {
  const observation = record(row.fontIdentityObservation);
  const resources = record(row.resourceProvenance);
  return (
    observation?.status !== "observed" ||
    stringItems(observation?.unknownReasons).length > 0 ||
    resources?.inventoryComplete !== true
  );
}
function rejectionReasons(row: JsonRecord): string[] {
  const unknownReason = text(row.unknownReason);
  return [
    ...stringItems(row.fontIdentityUnknownReasons),
    ...(unknownReason === undefined ? [] : [unknownReason]),
  ];
}
function failureDetail(row: JsonRecord): FailureDetail | undefined {
  const error = text(row.error);
  const reports = [...rejectionReasons(row), ...(error === undefined ? [] : [error])];
  return (
    OBSERVER_SCALER_REJECTION_CODES.find((token) =>
      reports.some((report) => report.includes(token)),
    ) ??
    DIAGNOSTIC_MARKERS.find(([marker]) => reports.some((report) => report.includes(marker)))?.[1] ??
    FONT_RECONCILIATION_REJECTION_STAGES.find((stage) => row.fontIdentityFailureStage === stage)
  );
}
function categoryFor(row: JsonRecord): FixedReasonCategory {
  if (text(row.error) !== undefined) return CAPTURE_EXCEPTION;
  if (!hasKrrCapture(row)) return MISSING_KRR_CAPTURE;
  if (hasResourceOrCdpProblem(row)) return RESOURCE_OR_CDP_PROBLEM;
  const reasons = rejectionReasons(row);
  if (knownReason(reasons, OBSERVER_REJECTION_REASONS)) return REJECTED_OBSERVER;
  if (knownReason(reasons, KRR_CHROME_MISMATCH_REASONS)) return KRR_CHROME_MISMATCH;
  return GENERIC_VERIFICATION_REJECTION;
}
export function catalogStage90RejectionDiagnostics(
  canonicalConditionIds: readonly string[],
  finalizedConditions: readonly JsonValue[],
): {
  schema: "krr-html84-stage90-rejection-diagnostics-v2";
  conditions: Diagnosis[];
} {
  return {
    schema: "krr-html84-stage90-rejection-diagnostics-v2",
    conditions: finalizedConditions.flatMap((value, index) => {
      const conditionId = canonicalConditionIds[index];
      const row = record(value);
      if (!conditionId || row?.status === "captured") return [];
      const detail = row && failureDetail(row);
      return [{ conditionId, category: categoryFor(row ?? {}), ...(detail && { detail }) }];
    }),
  };
}

import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import type { JsonValue } from "./mermaid-pair-manifest";
import { type FileRecord, validateCapacityReport } from "./native-build-receipt";
import {
  type ManagedReceipt,
  managedCapacityPreflightSchema,
} from "./native-cli-managed-build-schema";
import {
  type CapacityEvidence,
  type CapacityEvidenceSchema,
  type CapacityObservation,
  type CapacityPreflight,
  type PreflightLogDirectory,
  parseCapacityEvidence,
  verifyPreflightCommand,
  verifyPreflightOutputs,
} from "./native-cli-managed-cargo-capacity";
import { managedCapacitySchema } from "./native-cli-managed-input-schema";
import { parseManagedJson } from "./native-cli-managed-json";
import { read, requireBound, same } from "./native-cli-managed-process";
export function verifyPreflightObservation(
  pin: FileRecord,
  expectedPath: string,
  schema: "krr-native-cli-capacity-preflight-v1",
  root: string,
  python: string,
  attempt: string,
  attemptToken: string,
  logDirectory: PreflightLogDirectory,
  environment: { [key: string]: string },
): CapacityPreflight;
export function verifyPreflightObservation(
  pin: FileRecord,
  expectedPath: string,
  schema:
    | "krr-native-cli-capacity-preflight-cleanup-v1"
    | "krr-native-cli-capacity-preflight-refresh-v1",
  root: string,
  python: string,
  attempt: string,
  attemptToken: string,
  logDirectory: PreflightLogDirectory,
  environment: { [key: string]: string },
): CapacityObservation;
export function verifyPreflightObservation(
  pin: FileRecord,
  expectedPath: string,
  schema: CapacityEvidenceSchema,
  root: string,
  python: string,
  attempt: string,
  attemptToken: string,
  logDirectory: PreflightLogDirectory,
  environment: { [key: string]: string },
): CapacityEvidence {
  requireBound(pin.path === expectedPath, "capacity preflight evidence path differs");
  const evidence = parseCapacityEvidence(read(pin));
  requireBound(
    evidence.schema === schema && evidence.cwd === root,
    "capacity preflight evidence differs",
  );
  verifyPreflightOutputs(evidence, root, attempt, attemptToken, logDirectory, environment);
  verifyPreflightCommand(evidence, root, python);
  return evidence;
}
export function verifyAcceptedPreflight(receipt: ManagedReceipt): CapacityPreflight {
  const attempt = path.dirname(receipt.request.path);
  const acceptedContents = managedCapacityPreflightSchema.parse(read(receipt.capacityPreflight));
  const accepted = verifyPreflightObservation(
    receipt.capacityPreflight,
    path.join(attempt, "capacity-preflight.json"),
    "krr-native-cli-capacity-preflight-v1",
    receipt.cwd,
    receipt.snapshotAfter.tools.python3.path,
    attempt,
    receipt.attemptToken,
    acceptedContents.refreshObservation === null
      ? "capacity-preflight"
      : "capacity-preflight-refresh",
    receipt.snapshotAfter.environment,
  );
  return managedCapacityPreflightSchema.parse(accepted);
}
export function verifyPreflightReport(value: JsonValue, root: string): void {
  const report = z.record(z.string(), z.unknown()).parse(value);
  validateCapacityReport(value, "capacity preflight", root);
  requireBound(
    report.cleanup_status === "not-needed" &&
      Array.isArray(report.removed) &&
      report.removed.length === 0 &&
      (report.cleanup_attempts === undefined ||
        (Array.isArray(report.cleanup_attempts) && report.cleanup_attempts.length === 0)),
    "accepted capacity preflight includes cleanup",
  );
}
export function verifyCleanupRefreshAgreement(
  accepted: CapacityPreflight,
  cleanup: CapacityObservation,
  refresh: CapacityObservation,
  root: string,
): void {
  same(accepted.argv, cleanup.argv, "cleanup capacity preflight argv");
  same(accepted.argv, refresh.argv, "refresh capacity preflight argv");
  same(accepted.report, refresh.report, "fresh capacity preflight report");
  same(accepted.lifecycle, refresh.lifecycle, "fresh capacity preflight lifecycle");
  same(accepted.stdout, refresh.stdout, "fresh capacity preflight stdout");
  same(accepted.stderr, refresh.stderr, "fresh capacity preflight stderr");
  const rawCleanup = parseManagedJson(
    fs.readFileSync(cleanup.stdout.path, "utf8"),
    "cleanup capacity report",
  );
  verifyCleanupCapacityReport(rawCleanup, root);
}
function verifyCleanupCapacityReport(value: JsonValue, root: string): void {
  const initial = z.record(z.string(), z.unknown()).parse(value);
  const policy = managedCapacitySchema.shape.capacityPolicy.strip().parse(initial);
  requireBound(
    (initial.cleanup_status === "completed" || initial.cleanup_status === "incomplete") &&
      initial.metric_available === true &&
      initial.clean_exitcode === 0 &&
      initial.over_capacity === true &&
      typeof initial.current_bytes === "number" &&
      Number.isSafeInteger(initial.current_bytes) &&
      initial.current_bytes > policy.threshold_bytes &&
      initial.remaining_over_capacity === false &&
      typeof initial.post_clean_bytes === "number" &&
      Number.isSafeInteger(initial.post_clean_bytes) &&
      initial.post_clean_bytes >= 0 &&
      initial.post_clean_bytes <= policy.threshold_bytes &&
      policy.target === path.join(root, "target"),
    "cleanup capacity preflight report differs",
  );
}

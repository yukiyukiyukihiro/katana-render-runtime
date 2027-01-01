import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { z } from "zod";
import {
  digestStringRecord,
  type FileRecord,
  validateCapacityReport,
} from "./native-build-receipt";
import {
  managedCapacityObservationSchema,
  managedCapacityPreflightSchema,
  managedLifecycleSchema,
  managedOwnedSchema,
} from "./native-cli-managed-build-schema";
import {
  capacityStatePath,
  capacityThresholdBytes,
  cargoArtifactSchema,
  managedCapacitySchema,
} from "./native-cli-managed-input-schema";
import { parseManagedJson } from "./native-cli-managed-json";
import { owned, read, requireBound, same } from "./native-cli-managed-process";
export function validateManagedCliArtifact(
  value: unknown,
): ReturnType<typeof cargoArtifactSchema.parse> {
  const artifact = cargoArtifactSchema.parse(value);
  same(artifact.features, [], "CLI artifact selected features");
  return artifact;
}
export function verifyManagedCapacity(root: string, before: FileRecord, after: FileRecord): void {
  const measurement = managedCapacitySchema.shape.capacityPolicy.extend({
    state: z.literal(path.join(root, capacityStatePath)),
    current_bytes: z.number().int().nonnegative().max(capacityThresholdBytes),
    over_capacity: z.literal(false),
    metric_available: z.literal(true),
  });
  const execution = measurement
    .extend({
      removed: z.array(z.unknown()),
      cleanup_status: z.literal("not-needed"),
      actual_removed_bytes: z.literal(0),
      post_clean_bytes: z.null(),
      remaining_over_capacity: z.literal(false),
      baseline_eligible: z.boolean(),
    })
    .passthrough()
    .refine(
      (report) => report.baseline_eligible === (report.current_bytes === 0),
      "baseline eligibility must reflect an empty pre-build target",
    );
  const beforeValue = read(before),
    afterValue = read(after);
  for (const value of [beforeValue, afterValue])
    validateCapacityReport(value, "managed capacity", root);
  requireBound(execution.parse(beforeValue).removed.length === 0, "capacity cleanup occurred");
  measurement.strict().parse(afterValue);
}
export type CapacityPreflight = ReturnType<typeof managedCapacityPreflightSchema.parse>;
export type CapacityObservation = ReturnType<typeof managedCapacityObservationSchema.parse>;
export type CapacityEvidence = CapacityPreflight | CapacityObservation;
export type CapacityEvidenceSchema = CapacityEvidence["schema"];
export type PreflightLogDirectory = "capacity-preflight" | "capacity-preflight-refresh";
export function parseCapacityEvidence(value: unknown): CapacityEvidence {
  const accepted = managedCapacityPreflightSchema.safeParse(value);
  return accepted.success ? accepted.data : managedCapacityObservationSchema.parse(value);
}
export function verifyPreflightOutputs(
  evidence: CapacityEvidence,
  root: string,
  attempt: string,
  attemptToken: string,
  logDirectory: PreflightLogDirectory,
  environment: { [key: string]: string },
): void {
  const lifecycle = managedLifecycleSchema.parse(read(evidence.lifecycle));
  requireBound(
    path.basename(evidence.lifecycle.path) === "lifecycle.json" &&
      path.dirname(path.dirname(evidence.lifecycle.path)) === path.join(attempt, logDirectory),
    "capacity preflight log directory differs",
  );
  owned(
    managedOwnedSchema.parse({
      argv: evidence.argv,
      stdout: evidence.stdout,
      stderr: evidence.stderr,
      label: "capacity preflight",
      cwd: root,
      attemptToken,
      environment,
      environmentSha256: digestStringRecord(environment),
      pid: lifecycle.identity.pid,
      actualExit: evidence.actualExit,
      startedNs: evidence.startedNs,
      endedNs: evidence.endedNs,
      reaped: evidence.reaped,
      errors: [],
    }),
    evidence.lifecycle,
    "preflight",
  );
  const actualReport = parseManagedJson(
    fs.readFileSync(evidence.stdout.path, "utf8"),
    "capacity preflight report",
  );
  same(actualReport, evidence.report, "capacity preflight raw report");
}
export function verifyPreflightCommand(
  evidence: CapacityEvidence,
  root: string,
  python: string,
): void {
  const expected = [
    python,
    path.join(root, "scripts/build/cargo_capacity_guard.py"),
    "--root",
    root,
    "--target",
    path.join(root, "target"),
    "--state",
    path.join(root, capacityStatePath),
    "--require-capacity",
    "--print-json",
  ];
  const fixedArguments = isDeepStrictEqual(evidence.argv, expected);
  const retainedDebugProfile =
    evidence.argv.length === expected.length + 2 &&
    isDeepStrictEqual(evidence.argv.slice(0, expected.length), expected) &&
    evidence.argv[expected.length] === "--retain-profile" &&
    evidence.argv[expected.length + 1] === path.join(root, "target/debug");
  requireBound(fixedArguments || retainedDebugProfile, "capacity preflight admission argv differs");
}

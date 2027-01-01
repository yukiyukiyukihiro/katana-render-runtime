import path from "node:path";
import type { buildObservation } from "./managed-reader-build-observation";
import type { FileRecord } from "./native-build-receipt";
import { managedCapacityPreflightSchema } from "./native-cli-managed-build-schema";
export function preflightEvidenceFixture(
  context: ReturnType<typeof buildObservation>,
  withCapacityCleanup: boolean,
) {
  const { policy, capacity, tool, root, owned, json, token } = context;
  const preflightReport = {
    ...policy,
    state: capacity.state.path,
    current_bytes: 1,
    over_capacity: false,
    metric_available: true,
    removed: [],
    cleanup_status: "not-needed",
    actual_removed_bytes: 0,
    post_clean_bytes: null,
    remaining_over_capacity: false,
    baseline_eligible: false,
  };
  const preflightArgv = [
    tool("python3").path,
    path.join(root, "scripts/build/cargo_capacity_guard.py"),
    "--root",
    root,
    "--target",
    path.join(root, "target"),
    "--state",
    path.join(root, "tmp/.cargo-capacity-guard-v2.json"),
    "--require-capacity",
    "--print-json",
  ];
  const preflightRun = (label: string, stdoutReport: Record<string, unknown>, pid: number) =>
    owned("preflight", label, preflightArgv, pid, label, JSON.stringify(stdoutReport));
  const preflightRecord = (
    schema: string,
    run: ReturnType<typeof preflightRun>,
    report: Record<string, unknown>,
  ) => ({
    schema,
    argv: run.observation.argv,
    cwd: run.observation.cwd,
    actualExit: run.observation.actualExit,
    reaped: run.observation.reaped,
    stdout: run.observation.stdout,
    stderr: run.observation.stderr,
    lifecycle: run.lifecycle,
    startedNs: run.observation.startedNs,
    endedNs: run.observation.endedNs,
    report,
  });
  let cleanupObservation: FileRecord | null = null;
  let refreshObservation: FileRecord | null = null;
  let acceptedRun = preflightRun("capacity-preflight", preflightReport, 106);
  if (withCapacityCleanup) {
    const cleanupReport = {
      ...policy,
      state: capacity.state.path,
      current_bytes: 16106128360,
      over_capacity: true,
      metric_available: true,
      removed: ["finite artifact eviction"],
      cleanup_status: "incomplete",
      clean_exitcode: 0,
      post_clean_bytes: 16106126360,
      remaining_over_capacity: false,
      cleanup_attempts: [{ exit_code: 0, dry_run: false }],
      finite_cleanup: {},
    };
    const cleanupRun = preflightRun("capacity-preflight-cleanup", cleanupReport, 107);
    const cleanupEvidence = preflightRecord(
      "krr-native-cli-capacity-preflight-cleanup-v1",
      cleanupRun,
      cleanupReport,
    );
    cleanupObservation = json(
      `tmp/${token}/capacity-preflight-cleanup-observation.json`,
      cleanupEvidence,
    );
    const refreshRun = preflightRun("capacity-preflight-refresh", preflightReport, 108);
    const refreshEvidence = preflightRecord(
      "krr-native-cli-capacity-preflight-refresh-v1",
      refreshRun,
      preflightReport,
    );
    refreshObservation = json(
      `tmp/${token}/capacity-preflight-refresh-observation.json`,
      refreshEvidence,
    );
    acceptedRun = refreshRun;
  }
  const preflightEvidence = managedCapacityPreflightSchema.parse({
    ...preflightRecord("krr-native-cli-capacity-preflight-v1", acceptedRun, preflightReport),
    cleanupObservation,
    refreshObservation,
  });
  const capacityPreflight = json(`tmp/${token}/capacity-preflight.json`, preflightEvidence);

  return { ...context, capacityPreflight };
}

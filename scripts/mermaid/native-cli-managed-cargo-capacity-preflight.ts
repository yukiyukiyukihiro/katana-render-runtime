import fs from "node:fs";
import path from "node:path";
import type {
  ManagedObservation,
  ManagedReceipt,
  ManagedRequest,
} from "./native-cli-managed-build-schema";
import type { CapacityPreflight } from "./native-cli-managed-cargo-capacity";
import {
  verifyAcceptedPreflight,
  verifyCleanupRefreshAgreement,
  verifyPreflightObservation,
  verifyPreflightReport,
} from "./native-cli-managed-cargo-preflight-observation";
import { parseManagedJson } from "./native-cli-managed-json";
import { owned, requireBound, same } from "./native-cli-managed-process";

function verifyCleanupPreflightPair(receipt: ManagedReceipt, accepted: CapacityPreflight): void {
  const root = receipt.cwd;
  const attempt = path.dirname(receipt.request.path);
  const cleanupPin = accepted.cleanupObservation;
  const refreshPin = accepted.refreshObservation;
  if (cleanupPin === null || refreshPin === null)
    throw new Error("Managed native CLI capacity preflight evidence pair differs");
  const cleanup = verifyPreflightObservation(
    cleanupPin,
    path.join(attempt, "capacity-preflight-cleanup-observation.json"),
    "krr-native-cli-capacity-preflight-cleanup-v1",
    root,
    receipt.snapshotAfter.tools.python3.path,
    attempt,
    receipt.attemptToken,
    "capacity-preflight",
    receipt.snapshotAfter.environment,
  );
  const refresh = verifyPreflightObservation(
    refreshPin,
    path.join(attempt, "capacity-preflight-refresh-observation.json"),
    "krr-native-cli-capacity-preflight-refresh-v1",
    root,
    receipt.snapshotAfter.tools.python3.path,
    attempt,
    receipt.attemptToken,
    "capacity-preflight-refresh",
    receipt.snapshotAfter.environment,
  );
  verifyCleanupRefreshAgreement(accepted, cleanup, refresh, root);
}
export function verifyManagedCapacityPreflight(receipt: ManagedReceipt): void {
  const accepted = verifyAcceptedPreflight(receipt);
  const rawReport = parseManagedJson(
    fs.readFileSync(accepted.stdout.path, "utf8"),
    "accepted capacity preflight report",
  );
  verifyPreflightReport(rawReport, receipt.cwd);
  const hasCleanup = accepted.cleanupObservation !== null;
  requireBound(
    hasCleanup === (accepted.refreshObservation !== null),
    "capacity preflight evidence pair differs",
  );
  if (hasCleanup) verifyCleanupPreflightPair(receipt, accepted);
}
export function verifyRustupResolutionQueries(
  receipt: ManagedReceipt,
  request: ManagedRequest,
  cargo: ManagedObservation["ownedCargo"],
  queries: ManagedObservation["rustupResolutionQueries"],
): void {
  const tools = receipt.snapshotAfter.tools;
  const seen = new Set(
    queries.map((query) => verifyRustupResolutionQuery(receipt, request, tools, query)),
  );
  requireBound(
    seen.has("cargo") &&
      seen.has("rustc") &&
      queries.some((query) => BigInt(query.observation.endedNs) <= BigInt(cargo.startedNs)) &&
      queries.some((query) => BigInt(query.observation.startedNs) >= BigInt(cargo.endedNs)),
    "Rustup query pair/endpoints are incomplete",
  );
}
function verifyRustupResolutionQuery(
  receipt: ManagedReceipt,
  request: ManagedRequest,
  tools: ManagedReceipt["snapshotAfter"]["tools"],
  query: ManagedObservation["rustupResolutionQueries"][number],
): "cargo" | "rustc" {
  const name = query.observation.argv[2];
  if (name !== "cargo" && name !== "rustc") throw new Error("Managed Rustup query tool differs");
  owned(query.observation, query.lifecycle, "tool-query");
  same(
    query.observation.argv,
    [receipt.snapshotAfter.toolLaunchers[name].resolvedPath, "which", name],
    "Rustup query argv",
  );
  same(query.observation.environment, request.environment, "Rustup query environment");
  requireBound(
    query.observation.cwd === receipt.cwd &&
      query.observation.attemptToken === receipt.attemptToken &&
      query.observation.label === `probe-rustup-${name}` &&
      query.lifecycle.path.startsWith(path.join(path.dirname(receipt.request.path), "lifecycle")),
    "Rustup query attempt binding differs",
  );
  requireBound(
    fs.readFileSync(query.observation.stdout.path, "utf8") === `${tools[name].path}\n` &&
      fs.statSync(query.observation.stderr.path).size === 0,
    "Rustup resolved executable output differs",
  );
  return name;
}

import path from "node:path";
import { verifyRustFactsHost } from "../runtime-bundles/runtime-rust-facts-host";
import { canonicalRegularFile, verifyFileRecord } from "./native-build-receipt";
import type {
  ManagedReceipt,
  ManagedRequest,
  managedObservationSchema,
} from "./native-cli-managed-build-schema";
import {
  owned,
  requireBound,
  same,
  verifyManagedProcessEnvironment,
  verifyManagedRoles,
} from "./native-cli-managed-process";
export function verifyManagedRequest(
  receipt: ManagedReceipt,
  receiptPath: string,
  attempt: string,
  request: ManagedRequest,
  observation: ReturnType<typeof managedObservationSchema.parse>,
  execution: ManagedReceipt["binary"],
  expectedBinary: string,
): void {
  verifyManagedRoles(receipt, request, observation, receiptPath);
  same(
    observation.pinsAfter.unsupportedCargoConfigsAbsent,
    verifyManagedProcessEnvironment(receipt),
    "Cargo configuration absence inventory",
  );
  requireBound(
    receipt.request.path === path.join(attempt, "request.json") &&
      receipt.observation.path === path.join(attempt, "observation.json"),
    "request/observation role differs",
  );
  same(request.attemptToken, receipt.attemptToken, "request nonce");
  same(observation.request, receipt.request, "observed request pin");
  same(observation.attemptToken, receipt.attemptToken, "observation nonce");
  for (const key of [
    "sourceManifest",
    "sourceDigest",
    "metadata",
    "metadataObservation",
    "expectedPackage",
    "expectedTarget",
    "cargo",
    "rustc",
    "cargoLauncher",
    "rustcLauncher",
    "guardCodePins",
  ] as const)
    same(observation[key], request[key], key);
  requireBound(
    request.cwd === receipt.cwd &&
      request.target === path.join(receipt.cwd, "target") &&
      (receipt.schema === "krr-native-cli-managed-build-v4"
        ? expectedBinary === execution.path
        : request.binaryPath === canonicalRegularFile(expectedBinary, "managed CLI binary")) &&
      request.binaryPath === path.join(receipt.cwd, "target/debug/krr") &&
      request.expectedPackage.manifestPath ===
        path.join(receipt.cwd, "crates/katana-render-runtime-cli/Cargo.toml") &&
      request.expectedTarget.srcPath ===
        path.join(receipt.cwd, "crates/katana-render-runtime-cli/src/main.rs") &&
      BigInt(request.expiresMonotonicNs) - BigInt(request.issuedMonotonicNs) === 120000000000n &&
      BigInt(observation.ownedCargo.spawnObservedMonotonicNs) >=
        BigInt(request.issuedMonotonicNs) &&
      BigInt(observation.ownedCargo.spawnObservedMonotonicNs) < BigInt(request.expiresMonotonicNs),
    "request path/deadline differs",
  );
  same(request.environment, receipt.snapshotAfter.environment, "request child environment");
  same(
    request.environmentSha256,
    receipt.snapshotAfter.environmentSha256,
    "request environment digest",
  );
  const outerEnvironment: { [key: string]: string } = {
    ...request.environment,
    KRR_NATIVE_CLI_GUARD_REQUEST: receipt.request.path,
    KRR_NATIVE_CLI_GUARD_REQUEST_SHA256: receipt.request.sha256,
  };
  delete outerEnvironment.PWD;
  delete outerEnvironment._;
  same(receipt.buildObservation.environment, outerEnvironment, "exact outer Just environment");
  requireBound(
    receipt.buildObservation.attemptToken === receipt.attemptToken &&
      receipt.buildObservation.cwd === receipt.cwd &&
      receipt.buildObservation.label === "probe-6-native-cli-build",
    "outer build attempt binding differs",
  );
}
export function verifyHostPrebuild(receipt: ManagedReceipt, request: ManagedRequest): void {
  const proof = receipt.hostPrebuild.observation;
  owned(proof, receipt.hostPrebuild.lifecycle, "build");
  const expectedReceiptPath = path.join(
    receipt.cwd,
    "tmp/quality/rust-facts-host/current/receipt.json",
  );
  requireBound(
    receipt.hostPrebuild.receipt.path === expectedReceiptPath,
    "host prebuild receipt path differs",
  );
  verifyFileRecord(receipt.hostPrebuild.receipt, "managed Rust facts host receipt");
  verifyRustFactsHost(receipt.cwd, receipt.hostPrebuild.receipt.path, request.environment);
  same(proof.environment, request.environment, "host prebuild environment");
  same(
    proof.argv,
    [
      receipt.snapshotAfter.tools.rtk.path,
      "proxy",
      receipt.snapshotAfter.toolLaunchers.just?.path ?? receipt.snapshotAfter.tools.just.path,
      "rust-facts-host-prebuild",
    ],
    "host prebuild argv",
  );
  requireBound(
    proof.attemptToken === receipt.attemptToken &&
      proof.cwd === receipt.cwd &&
      proof.label === "rust-facts-host-prebuild" &&
      BigInt(proof.endedNs) < BigInt(receipt.buildObservation.startedNs),
    "host prebuild order/attempt differs",
  );
}

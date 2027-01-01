import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import {
  canonicalRegularFile,
  verifyCurrentBinaryIdentity,
  verifyFileRecord,
} from "./native-build-receipt";
import { verifyHostPrebuild } from "./native-cli-managed-build-request";
import {
  type ManagedReceipt,
  type ManagedRequest,
  type managedObservationSchema,
  managedSourceSchema,
} from "./native-cli-managed-build-schema";
import { verifyManagedCargo } from "./native-cli-managed-cargo";
import { guardCodeNames } from "./native-cli-managed-inputs-control-manifest";
import { owned, read, requireBound, same } from "./native-cli-managed-process";
export function verifyManagedToolPins(
  receipt: ManagedReceipt,
  request: ManagedRequest,
  observation: ReturnType<typeof managedObservationSchema.parse>,
): void {
  verifyHostPrebuild(receipt, request);
  same(request.cargo, receipt.snapshotAfter.tools.cargo, "request Cargo tool");
  same(request.rustc, receipt.snapshotAfter.tools.rustc, "request Rustc tool");
  same(request.cargoLauncher, receipt.snapshotAfter.toolLaunchers.cargo, "request Cargo launcher");
  same(request.rustcLauncher, receipt.snapshotAfter.toolLaunchers.rustc, "request Rustc launcher");
  requireBound(/^\/[a-z0-9_@%+=:,./-]+$/i.test(request.cargo.path), "Cargo shell path differs");
  same(request.capacityAdmission, receipt.snapshotAfter.capacityAdmission, "request capacity");
  same(observation.capacityProtection, request.capacityAdmission, "observed capacity");
  same(
    request.guardCodePins,
    guardCodeNames.map((name) =>
      receipt.snapshotAfter.control.find(
        (pin) => pin.path === path.join(receipt.cwd, "scripts/build", name),
      ),
    ),
    "guard code inventory",
  );
}
export function verifyManagedSource(
  receipt: ManagedReceipt,
  attempt: string,
  request: ManagedRequest,
  observation: ReturnType<typeof managedObservationSchema.parse>,
): ReturnType<typeof managedSourceSchema.parse> {
  const source = managedSourceSchema.parse(read(request.sourceManifest));
  same(source, managedSourceSchema.parse(read(receipt.expectedSource)), "request source admission");
  requireBound(
    source.digest === request.sourceDigest &&
      request.sourceManifest.path === path.join(attempt, "source-manifest.json"),
    "source manifest role/digest differs",
  );
  verifyManagedCargo(receipt, request, observation);
  return source;
}
export function verifyManagedExecution(
  receipt: ManagedReceipt,
  attempt: string,
  execution: ManagedReceipt["binary"],
  source: ReturnType<typeof managedSourceSchema.parse>,
  observation: ReturnType<typeof managedObservationSchema.parse>,
  expectedRuntime: string,
): void {
  same(receipt.binary, observation.binaryAfter, "observed binary identity");
  if (receipt.schema === "krr-native-cli-managed-build-v4") {
    same(receipt.frozenFrom, receipt.binary, "frozen binary origin");
    requireBound(
      execution.path === path.join(attempt, "frozen/krr") &&
        execution.sha256 === receipt.binary.sha256 &&
        execution.size === receipt.binary.size &&
        (execution.device !== receipt.binary.device || execution.inode !== receipt.binary.inode),
      "frozen binary identity differs",
    );
    fs.accessSync(execution.path, fs.constants.X_OK);
  }
  verifyFileRecord(execution, "managed execution binary");
  verifyCurrentBinaryIdentity(execution);
  requireBound(
    receipt.runtimeAssetPins.some(
      (pin) =>
        pin.path === canonicalRegularFile(expectedRuntime, "selected runtime") &&
        source.files.some((row) => isDeepStrictEqual(row, pin)),
    ),
    "selected runtime absent from source",
  );
}
export function verifyManagedToolProbes(receipt: ManagedReceipt, request: ManagedRequest): void {
  for (const [index, probe] of receipt.toolProbes.entries()) {
    owned(probe.observation, probe.lifecycle, "tool-query");
    requireBound(
      probe.observation.attemptToken === receipt.attemptToken &&
        probe.observation.cwd === receipt.cwd,
      "tool probe attempt binding differs",
    );
    same(probe.observation.environment, request.environment, "tool probe environment");
    const name = index === 0 ? "cargo" : "rustc";
    same(
      probe.observation.argv,
      [
        receipt.snapshotAfter.tools.rtk.path,
        "proxy",
        receipt.snapshotAfter.toolLaunchers[name].path,
        name === "cargo" ? "--version" : "-Vv",
      ],
      "tool probe argv",
    );
    requireBound(fs.statSync(probe.observation.stdout.path).size > 0, "empty tool version");
  }
}

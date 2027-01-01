import fs from "node:fs";
import path from "node:path";
import { fileSha256, parseJsonValue } from "./mermaid-pair-manifest";
import {
  assertReceiptStatus,
  nonemptyString,
  stringArray,
  stringRecord,
  validateBuildCommand,
  validateOwnedBuild,
} from "./native-build-receipt-artifact-envelope";
import {
  parseObserverRequest,
  validateNativeCapacityProtection,
} from "./native-build-receipt-capacity-protection";
import { digestStringRecord, validateCapacityReport } from "./native-build-receipt-capacity-report";
import { validateCompilerArtifact } from "./native-build-receipt-compiler-artifact";
import {
  fileRecordArray,
  validateBinaryProvenance,
} from "./native-build-receipt-current-binary-identity";
import {
  assertCurrentGitSourceSet,
  parseSourceManifest,
  validateBuildSource,
} from "./native-build-receipt-current-git-source";
import { validateReceiptCodeAndSnapshots } from "./native-build-receipt-observation-snapshots";
import { validateProducerEnvironment } from "./native-build-receipt-producer-environment";
import {
  canonicalRegularFile,
  fileRecord,
  type NativeBuildReceiptSummary,
  objectValue,
  shaField,
  verifyFileRecord,
} from "./native-build-receipt-summary";
import { verifyManagedNativeBuildReceipt } from "./native-cli-managed-build";
import {
  frozenManagedBuildSchemaName,
  managedBuildSchemaName,
} from "./native-cli-managed-build-schema";
import { declaresManagedReceipt, parseManagedJson } from "./native-cli-managed-json";
export function verifyNativeBuildReceipt(
  receiptPath: string,
  expectedBinaryPath: string,
  expectedRuntimePath: string,
  expectedWorkingDirectory = process.cwd(),
): NativeBuildReceiptSummary {
  const canonicalReceiptPath = canonicalRegularFile(receiptPath, "build receipt");
  const receiptSha256 = fileSha256(canonicalReceiptPath);
  const serialized = fs.readFileSync(canonicalReceiptPath, "utf8");
  const root = objectValue(
    parseJsonValue(serialized, "native build receipt"),
    "native build receipt",
  );
  if (
    root.schema === managedBuildSchemaName ||
    root.schema === frozenManagedBuildSchemaName ||
    declaresManagedReceipt(serialized, managedBuildSchemaName) ||
    declaresManagedReceipt(serialized, frozenManagedBuildSchemaName)
  ) {
    const summary = verifyManagedNativeBuildReceipt(
      parseManagedJson(serialized, "managed native build receipt"),
      canonicalReceiptPath,
      expectedBinaryPath,
      expectedRuntimePath,
      expectedWorkingDirectory,
    );
    if (summary.receiptSha256 !== receiptSha256) {
      throw new Error("Managed native build receipt changed during verification");
    }
    return summary;
  }
  assertReceiptStatus(root);

  const build = objectValue(root.build, "build");
  const workingDirectory = validateOwnedBuild(build, expectedWorkingDirectory);
  validateBuildCommand(build);
  const argv = stringArray(build.argv, "build argv");
  if (argv.length === 0) throw new Error("Native build receipt does not contain build arguments");
  const stdout = fileRecord(build.stdout, "build stdout");
  const stderr = fileRecord(build.stderr, "build stderr");
  verifyFileRecord(stdout, "build stdout");
  verifyFileRecord(stderr, "build stderr");
  stringArray(build.flags, "build flags");
  const environment = stringRecord(build.environment, "build environment");
  if (
    shaField(build.environmentSha256, "build environment SHA") !== digestStringRecord(environment)
  ) {
    throw new Error("Native build environment digest is invalid");
  }

  const binary = fileRecord(root.binary, "binary");
  verifyFileRecord(binary, "native CLI binary");
  const canonicalBinaryPath = canonicalRegularFile(expectedBinaryPath, "native CLI binary");
  if (binary.path !== canonicalBinaryPath) {
    throw new Error("Native build receipt points to a different CLI binary");
  }

  const cargoLock = fileRecord(root.cargoLock, "Cargo.lock");
  verifyFileRecord(cargoLock, "Cargo.lock");
  if (cargoLock.path !== path.join(workingDirectory, "Cargo.lock")) {
    throw new Error("Native build receipt points to a different Cargo.lock");
  }

  const toolchain = objectValue(root.toolchain, "toolchain");
  const rustc = fileRecord(toolchain.rustc, "rustc");
  const cargo = fileRecord(toolchain.cargo, "cargo");
  verifyFileRecord(rustc, "rustc toolchain");
  verifyFileRecord(cargo, "Cargo toolchain");
  if (path.basename(rustc.path) !== "rustc" || path.basename(cargo.path) !== "cargo") {
    throw new Error("Native build receipt must pin resolved rustc and Cargo executables");
  }
  nonemptyString(toolchain.rustcVersionVv, "rustc version");
  nonemptyString(toolchain.cargoVersion, "Cargo version");
  validateCapacityReport(root.capacityPreflight, "capacity preflight", workingDirectory);
  validateCapacityReport(root.capacityPost, "capacity postflight", workingDirectory);
  validateBinaryProvenance(root.binaryProvenance, binary, workingDirectory, stdout, stderr);

  const sourceSnapshot = validateBuildSource(root.source, cargoLock);
  const { manifestPath, manifestSha256, sourceDigest, sourceFiles } = sourceSnapshot;
  const manifest = parseSourceManifest(manifestPath);
  assertCurrentGitSourceSet(workingDirectory, manifest.files);
  const runtimeAssetPins = fileRecordArray(root.runtimeAssetPins, "runtime asset pins");
  if (runtimeAssetPins.length === 0) {
    throw new Error("Native build receipt has no runtime asset pins");
  }
  for (const item of runtimeAssetPins) verifyFileRecord(item, "runtime asset pin");
  const canonicalRuntimePath = canonicalRegularFile(expectedRuntimePath, "Mermaid runtime");
  if (!runtimeAssetPins.some((item) => item.path === canonicalRuntimePath)) {
    throw new Error("Native build receipt does not pin the selected Mermaid runtime");
  }
  const snapshotBindings = validateReceiptCodeAndSnapshots(
    root,
    sourceFiles,
    toolchain,
    runtimeAssetPins,
    cargoLock,
    binary,
  );
  const { codePins, observedTools } = snapshotBindings;
  const buildArgv = stringArray(build.argv, "build argv");
  if (buildArgv[0] !== observedTools.rtk.path || buildArgv[2] !== observedTools.just.path) {
    throw new Error("Owned krr-build command differs from the pinned rtk/just resolutions");
  }
  const compilerArtifact = objectValue(root.compilerArtifact, "Cargo compiler artifact proof");
  const observerRequest = fileRecord(compilerArtifact.request, "Cargo observer request");
  verifyFileRecord(observerRequest, "Cargo observer request");
  const protectionEnvironment = validateNativeCapacityProtection(
    root.capacityProtection,
    build,
    compilerArtifact,
    parseObserverRequest(observerRequest.path),
  );
  validateProducerEnvironment(
    environment,
    observerRequest,
    codePins,
    observedTools.python3,
    protectionEnvironment,
  );
  validateCompilerArtifact(
    root.compilerArtifact,
    build,
    binary,
    cargo,
    sourceFiles,
    manifestPath,
    manifestSha256,
    sourceDigest,
    workingDirectory,
    toolchain,
    runtimeAssetPins,
    environment,
    codePins,
    observedTools.rtk,
  );

  return {
    receiptPath: canonicalReceiptPath,
    receiptSha256,
    sourceManifestPath: manifestPath,
    sourceManifestSha256: manifestSha256,
    sourceDigest,
    sourceFileCount: manifest.files.length,
    sourceFiles: manifest.files,
    binaryPath: binary.path,
    binarySha256: binary.sha256,
    cargoLockPath: cargoLock.path,
    cargoLockSha256: cargoLock.sha256,
    runtimeAssetPins,
  };
}

import path from "node:path";
import type { JsonValue } from "./mermaid-pair-manifest";
import {
  stringArray,
  validateNativeBuildArtifactEnvelope,
} from "./native-build-receipt-artifact-envelope";
import { validateObserverBindings } from "./native-build-receipt-observer-bindings";
import { validateCargoArtifactEvents } from "./native-build-receipt-observer-fields";
import { sameRecord, sameStringArray } from "./native-build-receipt-snapshot-bindings";
import {
  canonicalRegularFile,
  type FileRecord,
  fileRecord,
  objectValue,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function validateCompilerArtifact(
  value: JsonValue | undefined,
  build: { [key: string]: JsonValue },
  binary: FileRecord,
  cargo: FileRecord,
  sourceFiles: FileRecord[],
  sourceManifestPath: string,
  sourceManifestSha256: string,
  sourceDigest: string,
  workingDirectory: string,
  rootToolchain: { [key: string]: JsonValue },
  rootRuntimePins: FileRecord[],
  buildEnvironment: { [key: string]: string },
  rootCodePins: FileRecord[],
  observedRtk: FileRecord,
) {
  const attemptToken = stringValue(build.attemptToken, "build attempt token");
  validateNativeBuildArtifactEnvelope(value, attemptToken, sourceManifestSha256, sourceDigest);
  const proof = objectValue(value, "Cargo compiler artifact proof");
  const observerReceipt = fileRecord(proof.observerReceipt, "Cargo observer receipt");
  const request = fileRecord(proof.request, "Cargo observer request");
  const rawJson = fileRecord(proof.rawJson, "Cargo JSON output");
  const rawStderr = fileRecord(proof.rawStderr, "Cargo stderr output");
  const observedCargo = fileRecord(proof.cargo, "observed Cargo executable");
  const metadata = fileRecord(proof.metadata, "Cargo metadata output");
  const metadataObservation = fileRecord(proof.metadataObservation, "Cargo metadata observation");
  verifyFileRecord(observerReceipt, "Cargo observer receipt");
  verifyFileRecord(request, "Cargo observer request");
  verifyFileRecord(rawJson, "Cargo JSON output");
  verifyFileRecord(rawStderr, "Cargo stderr output");
  verifyFileRecord(observedCargo, "observed Cargo executable");
  verifyFileRecord(metadata, "Cargo metadata output");
  verifyFileRecord(metadataObservation, "Cargo metadata observation");
  if (!sameRecord(observedCargo, cargo)) {
    throw new Error("Cargo artifact proof uses a different Cargo executable");
  }
  const expectedPackage = objectValue(proof.expectedPackage, "expected Cargo package");
  const expectedPackageId = stringValue(expectedPackage.id, "expected package id");
  const expectedManifestPath = canonicalRegularFile(
    stringValue(expectedPackage.manifestPath, "expected package manifest"),
    "expected package manifest",
  );
  if (
    stringValue(expectedPackage.name, "expected package name") !== "katana-render-runtime-cli" ||
    !sourceFiles.some((item) => item.path === expectedManifestPath)
  ) {
    throw new Error("Cargo artifact proof does not identify the pinned CLI package manifest");
  }
  const expectedTarget = objectValue(proof.expectedTarget, "expected Cargo target");
  const targetPath = path.join(workingDirectory, "crates/katana-render-runtime-cli/src/main.rs");
  if (
    stringValue(expectedTarget.name, "expected target name") !== "krr" ||
    !sameStringArray(stringArray(expectedTarget.kind, "expected target kind"), ["bin"]) ||
    stringValue(expectedTarget.srcPath, "expected target source") !== targetPath ||
    !sourceFiles.some((item) => item.path === targetPath)
  ) {
    throw new Error("Cargo artifact proof does not identify the expected krr binary target");
  }
  const ownedCargo = objectValue(proof.ownedCargo, "owned Cargo process");
  const artifact = objectValue(proof.artifact, "Cargo compiler artifact event");
  const buildFinished = objectValue(proof.buildFinished, "Cargo build-finished event");
  if (
    stringValue(artifact.reason, "Cargo artifact reason") !== "compiler-artifact" ||
    stringValue(artifact.package_id, "Cargo artifact package id") !== expectedPackageId ||
    typeof artifact.fresh !== "boolean" ||
    stringValue(buildFinished.reason, "Cargo completion reason") !== "build-finished" ||
    buildFinished.success !== true
  ) {
    throw new Error("Cargo artifact proof is missing a successful matching artifact event");
  }
  validateCargoArtifactEvents(
    artifact,
    buildFinished,
    rawJson,
    expectedPackageId,
    targetPath,
    binary,
  );
  validateObserverBindings(
    proof,
    observerReceipt,
    request,
    rawJson,
    rawStderr,
    observedCargo,
    metadata,
    metadataObservation,
    sourceManifestPath,
    sourceManifestSha256,
    sourceDigest,
    attemptToken,
    expectedPackage,
    expectedTarget,
    ownedCargo,
    artifact,
    buildFinished,
    binary,
    workingDirectory,
    sourceFiles,
    rootToolchain,
    rootRuntimePins,
    buildEnvironment,
    rootCodePins,
    observedRtk,
  );
}

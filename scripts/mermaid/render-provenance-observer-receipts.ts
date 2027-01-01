import fs from "node:fs";
import path from "node:path";
import { digestStringRecord } from "./native-build-receipt";
import { recordFile } from "./native-render-provenance-fixture-capacity-protection";
import type { cargoMetadataFiles } from "./render-provenance-cargo-metadata-files";
export function observerReceipts(context: ReturnType<typeof cargoMetadataFiles>) {
  const {
    root,
    pins,
    toolPaths,
    runtime,
    toolchain,
    cargoLock,
    sourceRecords,
    binary,
    attemptToken,
    sourceManifest,
    manifestSha256,
    sourceDigest,
    expectedPackage,
    expectedTarget,
    cargo,
    metadata,
    metadataObservationFile,
    repository,
    binaryPath,
    environment,
    childEnvironment,
    cargoPath,
    rawJson,
    rawStderr,
    artifact,
    buildFinished,
  } = context;
  const codeManifestPath = path.join(root, "reviewed-code-manifest.json");
  fs.writeFileSync(
    codeManifestPath,
    JSON.stringify({ schema: "krr-native-build-producer-code-v1", files: pins.codePins }),
  );
  const reviewedCodeManifest = recordFile(codeManifestPath);
  const statePath = path.join(root, "state.json");
  fs.writeFileSync(statePath, JSON.stringify({ diagnostic: true }));
  const rtkRecord = recordFile(toolPaths.rtk);
  const justRecord = recordFile(toolPaths.just);
  const resolutionPins = Object.fromEntries(
    Object.entries(toolPaths).map(([name, filePath]) => [
      name,
      { invocationPath: path.join("/usr/local/bin", name), actual: recordFile(filePath) },
    ]),
  );
  const snapshotPins = {
    runtime: [runtime],
    toolchain,
    resolutions: resolutionPins,
    state: recordFile(statePath),
    code: pins.codePins,
    reviewedCodeManifest,
    config: { unsupportedCargoConfigsAbsent: [], supplementalFileHashes: [] },
    cargoLock,
  };
  const snapshotBeforePath = path.join(root, "snapshot-before.json");
  const snapshotAfterPath = path.join(root, "snapshot-after.json");
  const snapshotBase = {
    files: sourceRecords,
    cargoLock,
    toolchain,
    runtimeAssetPins: [runtime],
    binaryIdentity: null,
    pins: snapshotPins,
  };
  fs.writeFileSync(
    snapshotBeforePath,
    JSON.stringify({ ...snapshotBase, label: "before", binary: null }),
  );
  fs.writeFileSync(snapshotAfterPath, JSON.stringify({ ...snapshotBase, label: "after", binary }));
  const observationPins = {
    before: recordFile(snapshotBeforePath),
    after: recordFile(snapshotAfterPath),
  };
  const requestPath = path.join(root, "logs", "cargo-observer", "request.json");
  fs.mkdirSync(path.dirname(requestPath), { recursive: true });
  fs.writeFileSync(
    requestPath,
    JSON.stringify({
      schema: "krr-native-cargo-observer-request-v1",
      attemptToken,
      sourceManifest,
      sourceManifestSha256: manifestSha256,
      sourceDigest,
      expectedPackage,
      expectedTarget,
      cargo,
      metadata,
      metadataObservation: metadataObservationFile,
      cwd: repository,
      binaryPath,
      buildEnvironment: environment,
      environment: childEnvironment,
      pins,
    }),
  );
  const request = recordFile(requestPath);
  const observerReceiptPath = path.join(root, "logs", "cargo-observer.json");
  const ownedCargo = {
    argv: [
      cargoPath,
      "build",
      "-p",
      "katana-render-runtime-cli",
      "--message-format=json-render-diagnostics",
    ],
    cwd: repository,
    pid: 27183,
    actualExit: 0,
    attemptToken,
    environment: childEnvironment,
    environmentSha256: digestStringRecord(childEnvironment),
    stdout: rawJson,
    stderr: rawStderr,
    startedNs: "101",
    endedNs: "149",
    reaped: true,
    errors: [],
  };
  const observer = {
    schema: "krr-native-cargo-observer-receipt-v1",
    status: "completed",
    diagnosticOnly: true,
    accepted: false,
    attemptToken,
    request,
    rawJson,
    rawStderr,
    cargo,
    metadata,
    metadataObservation: metadataObservationFile,
    sourceManifestSha256: manifestSha256,
    sourceDigest,
    expectedPackage,
    expectedTarget,
    ownedCargo,
    artifact,
    buildFinished,
    pinsBefore: pins,
    pinsAfter: pins,
    errors: [],
  };
  fs.writeFileSync(observerReceiptPath, JSON.stringify(observer));
  const observerReceipt = recordFile(observerReceiptPath);

  return {
    ...context,
    reviewedCodeManifest,
    rtkRecord,
    justRecord,
    observationPins,
    request,
    ownedCargo,
    observerReceipt,
  };
}

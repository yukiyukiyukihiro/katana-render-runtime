import fs from "node:fs";
import path from "node:path";
import { digestStringRecord } from "./native-build-receipt";
import { recordFile } from "./native-render-provenance-fixture-capacity-protection";
import type { buildRepository } from "./render-provenance-build-repository";
export function cargoMetadataFiles(
  context: ReturnType<typeof buildRepository>,
  fresh: boolean,
  metadataLabel: string,
) {
  const {
    root,
    toolPaths,
    observerScriptPath,
    binaryPath,
    repository,
    runtimePath,
    stdoutPath,
    stderrPath,
    rustcPath,
    cargoPath,
    packageManifestPath,
    targetSourcePath,
    manifestPath,
    sourceRecords,
  } = context;
  const childEnvironment = {
    PATH: "/usr/bin:/bin",
    HOME: root,
    RUSTFLAGS: "-D warnings",
  };
  const environment = {
    ...childEnvironment,
    CARGO: `${toolPaths.python3} ${observerScriptPath}`,
    KRR_BUILD_OBSERVER_REQUEST: path.join(root, "logs/cargo-observer/request.json"),
    PYTHONDONTWRITEBYTECODE: "1",
  };
  const binary = recordFile(binaryPath);
  const binaryStats = fs.statSync(binaryPath, { bigint: true });
  const cargoLock = recordFile(path.join(repository, "Cargo.lock"));
  const runtime = recordFile(runtimePath);
  const stdout = recordFile(stdoutPath);
  const stderr = recordFile(stderrPath);
  const rustc = recordFile(rustcPath);
  const cargo = recordFile(cargoPath);
  const attemptToken = "build-attempt-contract-token";
  const packageId = `path+file://${repository}/crates/katana-render-runtime-cli#katana-render-runtime-cli@0.4.0`;
  const expectedPackage = {
    id: packageId,
    name: "katana-render-runtime-cli",
    manifestPath: packageManifestPath,
  };
  const expectedTarget = { name: "krr", kind: ["bin"], srcPath: targetSourcePath };
  const artifact = {
    reason: "compiler-artifact",
    package_id: packageId,
    target: { name: "krr", kind: ["bin"], src_path: targetSourcePath },
    profile: { test: false },
    features: [],
    filenames: [binaryPath],
    executable: binaryPath,
    fresh,
  };
  const buildFinished = { reason: "build-finished", success: true };
  const rawJsonPath = path.join(root, "logs", "cargo-messages.jsonl");
  const rawStderrPath = path.join(root, "logs", "cargo.stderr");
  fs.writeFileSync(rawJsonPath, `${JSON.stringify(artifact)}\n${JSON.stringify(buildFinished)}\n`);
  fs.writeFileSync(rawStderrPath, "");
  const rawJson = recordFile(rawJsonPath);
  const rawStderr = recordFile(rawStderrPath);
  const metadataPath = path.join(root, "logs", "cargo-metadata.json");
  fs.writeFileSync(
    metadataPath,
    JSON.stringify({
      version: 1,
      workspace_root: repository,
      packages: [
        {
          id: packageId,
          name: "katana-render-runtime-cli",
          manifest_path: packageManifestPath,
          targets: [{ name: "krr", kind: ["bin"], src_path: targetSourcePath }],
        },
      ],
    }),
  );
  const metadata = recordFile(metadataPath);
  const metadataStderrPath = path.join(root, "logs", "cargo-metadata.stderr");
  fs.writeFileSync(metadataStderrPath, "");
  const metadataObservationPath = path.join(root, "logs", "cargo-metadata-observation.json");
  const metadataObservation = {
    label: metadataLabel,
    argv: [
      toolPaths.rtk,
      "proxy",
      cargoPath,
      "metadata",
      "--frozen",
      "--format-version",
      "1",
      "--no-deps",
      "--manifest-path",
      path.join(repository, "Cargo.toml"),
    ],
    cwd: repository,
    pid: 27180,
    attemptToken,
    environment: childEnvironment,
    environmentSha256: digestStringRecord(childEnvironment),
    actualExit: 0,
    startedNs: "80",
    endedNs: "99",
    reaped: true,
    errors: [],
    stdout: metadata,
    stderr: recordFile(metadataStderrPath),
  };
  fs.writeFileSync(metadataObservationPath, JSON.stringify(metadataObservation));
  const metadataObservationFile = recordFile(metadataObservationPath);
  const sourceManifest = recordFile(manifestPath);
  const pins = {
    source: sourceRecords,
    toolchain: { rustc, cargo, rustcVersionVv: "rustc 1.90.0\n", cargoVersion: "cargo 1.90.0\n" },
    runtimeAssetPins: [runtime],
    codePins: [recordFile(observerScriptPath)],
  };
  const toolchain = pins.toolchain;

  return {
    ...context,
    childEnvironment,
    environment,
    binary,
    binaryStats,
    cargoLock,
    runtime,
    stdout,
    stderr,
    cargo,
    attemptToken,
    expectedPackage,
    expectedTarget,
    artifact,
    buildFinished,
    rawJson,
    rawStderr,
    metadata,
    metadataObservationFile,
    sourceManifest,
    pins,
    toolchain,
  };
}

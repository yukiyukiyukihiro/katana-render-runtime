import type { metadataRequest } from "./managed-reader-metadata-request";
import { identity } from "./native-cli-managed-build-test-fixture-identity";
export function buildArtifacts(context: ReturnType<typeof metadataRequest>) {
  const {
    environment,
    requestPin,
    owned,
    tool,
    snapshot,
    save,
    expectedPackage,
    main,
    token,
    root,
  } = context;
  const outerEnv: { [key: string]: string } = {
    ...environment,
    KRR_NATIVE_CLI_GUARD_REQUEST: requestPin.path,
    KRR_NATIVE_CLI_GUARD_REQUEST_SHA256: requestPin.sha256,
  };
  delete outerEnv.PWD;
  delete outerEnv._;
  const build = owned(
    "build",
    "build",
    [
      tool("rtk").path,
      "proxy",
      snapshot.toolLaunchers.just?.path ?? tool("just").path,
      "krr-build",
    ],
    102,
    "probe-6-native-cli-build",
    "unit outer output",
    outerEnv,
  );
  const binary = identity(save("target/debug/krr", "unexecuted unit binary data"));
  const artifact = {
    reason: "compiler-artifact",
    package_id: expectedPackage.id,
    target: { name: "krr", kind: ["bin"], src_path: main.path },
    executable: binary.path,
    fresh: true,
    filenames: [binary.path],
    features: [],
    profile: {
      opt_level: "0",
      debuginfo: 2,
      debug_assertions: true,
      overflow_checks: true,
      test: false,
    },
  };
  const finished = { reason: "build-finished", success: true };
  const cargo = {
    argv: [
      tool("rtk").path,
      "proxy",
      "cargo",
      "build",
      "-p",
      "katana-render-runtime-cli",
      "--message-format=json-render-diagnostics",
    ],
    stdout: save(
      `tmp/${token}/cargo.stdout.raw`,
      `${JSON.stringify(artifact)}\n${JSON.stringify(finished)}\n`,
    ),
    stderr: save(`tmp/${token}/cargo.stderr.raw`, ""),
    cwd: root,
    attemptToken: token,
    environment,
    environmentSha256: snapshot.environmentSha256,
    pid: 104,
    parentPid: 103,
    sessionId: 102,
    processGroupId: 102,
    spawnObservedMonotonicNs: "2",
    startedNs: "35",
    endedNs: "45",
    actualExit: 0,
    signal: null,
    reaped: true,
    rawFdsClosed: true,
    errors: [],
  };

  return { ...context, build, binary, artifact, finished, cargo };
}

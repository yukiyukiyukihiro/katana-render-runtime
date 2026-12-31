import fs from "node:fs";
import path from "node:path";
import { digestStringRecord, type FileRecord } from "./native-build-receipt";
import { managedOwnedSchema } from "./native-cli-managed-build-schema";
import { type ReaderFiles, readerFixtureFiles } from "./native-cli-managed-source-test-fixture";
import { lsofPin, readerTool } from "./native-cli-managed-tools-test-fixture";

// 出力ファイルの検査には Git の作業ツリーやビルド全体の記録を必要としない。
export function createBuildLifecycle(root: string) {
  const files = readerFixtureFiles(root);
  const rtk = readerTool(files.save, "rtk");
  const just = readerTool(files.save, "just");
  const lsof = lsofPin();
  const record = readerCommandRecorder(files, () => lsof, {
    PATH: path.dirname(rtk.path) + path.delimiter + process.env.PATH,
    HOME: path.join(root, "tmp/home"),
    RUSTFLAGS: "-D warnings",
  });
  return record(
    "build",
    "build",
    [rtk.path, "proxy", just.path, "krr-build"],
    102,
    "probe-6-native-cli-build",
    "unit outer output",
  );
}

export function readerCommandRecorder(
  { root, save, json, token }: ReaderFiles,
  tool: (name: "lsof") => FileRecord,
  environment: Record<string, string>,
) {
  const owned = (
    role: "build" | "metadata" | "preflight" | "tool-query",
    name: string,
    argv: string[],
    pid: number,
    label: string,
    bytes: string,
    env: { [key: string]: string } = environment,
    time?: { startedNs: string; endedNs: string },
  ) => {
    const preflightFolder =
      name === "capacity-preflight-refresh" ? "capacity-preflight-refresh" : "capacity-preflight";
    const folder =
      role === "preflight"
        ? `tmp/${token}/${preflightFolder}/preflight-unit`
        : `tmp/${token}/lifecycle/${name}`;
    const stdout = save(`${folder}/stdout.raw`, bytes),
      stderr = save(`${folder}/stderr.raw`, "");
    const startedNs = time?.startedNs ?? (role === "build" ? "30" : "10");
    const endedNs = time?.endedNs ?? (role === "build" ? "50" : "20");
    const observation = managedOwnedSchema.parse({
      argv,
      stdout,
      stderr,
      label,
      cwd: root,
      attemptToken: token,
      environment: env,
      environmentSha256: digestStringRecord(env),
      pid,
      actualExit: 0,
      startedNs,
      endedNs,
      reaped: true,
      errors: [],
    });
    const lifecycle = json(`${folder}/lifecycle.json`, {
      schema: "krr-performance-command-lifecycle-v1",
      argv,
      role,
      cwd: root,
      identity: {
        pid,
        parentPid: 99,
        sessionId: pid,
        processGroupId: pid,
        spawnObservedMonotonic: 1,
        observationLimit: "trusted dedicated session/group; non-atomic PID observations",
      },
      runLimitSeconds: { build: 1800, metadata: 120, preflight: 120, "tool-query": 30 }[role],
      cleanupLimitSeconds: 10,
      elapsedSeconds: 0.1,
      groupClosed: true,
      rawFdsClosed: true,
      descendantClosureProved: false,
      nativeRawFdClosure: {
        schema: "krr-native-raw-fd-closure-v1",
        toolBefore: tool("lsof"),
        toolAfter: tool("lsof"),
        argv: [tool("lsof").path, "-nP", "-FpgfatiD", "--", stdout.path, stderr.path],
        cwd: root,
        attemptToken: token,
        environment: env,
        environmentSha256: digestStringRecord(env),
        identity: {
          pid: pid + 10000,
          parentPid: 99,
          sessionId: pid + 10000,
          processGroupId: pid + 10000,
        },
        actualExit: 1,
        startedNs: String(BigInt(startedNs) + 1n),
        endedNs: String(BigInt(startedNs) + 2n),
        reaped: true,
        groupClosed: true,
        rawFdsClosed: true,
        runLimitSeconds: 1,
        cleanupLimitSeconds: 10,
        stdout: save(`${folder}/native-fd-stdout.raw`, ""),
        stderr: save(`${folder}/native-fd-stderr.raw`, ""),
        rawIdentities: [stdout, stderr].map((pin) => {
          const stat = fs.statSync(pin.path);
          return { device: stat.dev, inode: stat.ino };
        }),
        holders: [],
        descendantClosureProved: false,
      },
      exitCode: 0,
      failure: null,
      cleanupFailure: null,
      exitedLeaderSignalObservations: [],
      raw: [stdout, stderr].map(({ path, sha256 }) => ({ path, sha256 })),
    });
    return { observation, lifecycle };
  };
  return owned;
}

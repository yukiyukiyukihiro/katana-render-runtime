import fs from "node:fs";
import type {
  FixtureSourcePin,
  LanguageName,
  ManagedFullCompareRequest,
} from "./managed-full-compare-input";
import {
  type ManagedCommandResult,
  type ManagedToolPin,
  requireCommandSuccess,
  runManagedCommand,
} from "./managed-full-compare-process";
import type { verifyNativeFrameEvidence } from "./native-frame-evidence";
export interface ManagedStep {
  label: string;
  argv: string[];
  cwd: string;
  stdoutPath: string;
  stderrPath: string;
  exitPath: string;
  actualExitCode: number | null;
  signal: NodeJS.Signals | null;
  spawnError: string | null;
}
export interface LanguageAcceptance {
  language: LanguageName;
  fixtureCount: number;
  minimumScore: number;
  accepted: boolean;
  failedScores: Array<{ slug: string; score: number; minScore: number }>;
  failures: Array<{
    slug: string;
    reason: string;
    official: { width: number; height: number };
    actual: { width: number; height: number };
  }>;
  fixtureSources: FixtureSourcePin[];
  buildReceipt: string;
  nativeBindings: FilePin;
  rasterReceipt: FilePin;
  rasterProcessEvidence: FilePin;
  comparison: FilePin;
  bindingConfig: FilePin;
  nativeFrameEvidence?: FilePin;
  nativeFrameComparison?: FilePin;
  nativeProductComparison?: FilePin;
  nativeProductFailures?: FilePin;
  nativeFrameBuildProof: FilePin;
}
export interface FilePin {
  path: string;
  sha256: string;
  size: number;
}
export function createEmptyDirectory(directory: string): void {
  fs.mkdirSync(directory, { mode: 0o700 });
  const stat = fs.lstatSync(directory);
  if (stat.isSymbolicLink() || !stat.isDirectory() || fs.realpathSync(directory) !== directory) {
    throw new Error(`Managed output directory is not canonical: ${directory}`);
  }
}
export function commandTool(request: ManagedFullCompareRequest, argv: string[]): ManagedToolPin {
  if (argv[0] === request.tools.bun.path) return { kind: "bun", ...request.tools.bun };
  if (argv[0] === request.tools.python.path) return { kind: "python3", ...request.tools.python };
  throw new Error("Managed command executable does not match its pinned Bun/Python tool");
}
export function assertNativeFrameInputMode(
  input: ManagedFullCompareRequest["languages"]["en"],
): void {
  if (input.nativeFrameEvidence === undefined && input.nativeFrameCapture === undefined) {
    throw new Error("Formal Mermaid comparison requires a native frame sidecar or capture pin");
  }
  if (input.nativeFrameEvidence !== undefined && input.nativeFrameCapture === undefined) {
    throw new Error("Native frame evidence requires the managed probe/config/font pins");
  }
}
export function runStep(
  request: ManagedFullCompareRequest,
  outputRoot: string,
  steps: ManagedStep[],
  label: string,
  argv: string[],
) {
  const result = runManagedCommand(
    outputRoot,
    label,
    argv,
    request.repositoryRoot,
    commandTool(request, argv),
  );
  recordManagedStep(steps, result);
  requireCommandSuccess(result);
  return result;
}
export function recordManagedStep(steps: ManagedStep[], result: ManagedCommandResult): void {
  steps.push({
    label: result.label,
    argv: result.argv,
    cwd: result.cwd,
    stdoutPath: result.stdoutPath,
    stderrPath: result.stderrPath,
    exitPath: result.exitPath,
    actualExitCode: result.exitCode,
    signal: result.signal,
    spawnError: result.spawnError,
  });
}
export function readJson(filePath: string): unknown {
  return JSON.parse(fs.readFileSync(filePath, "utf8")) as unknown;
}
export function assertNativeFramePins(
  evidence: ReturnType<typeof verifyNativeFrameEvidence>,
  capture:
    | NonNullable<ManagedFullCompareRequest["languages"]["en"]["nativeFrameCapture"]>
    | undefined,
): void {
  if (capture === undefined) throw new Error("Native frame managed pins are missing");
  for (const [actual, expected, label] of [
    [evidence.probeBinary, capture.probeBinary, "probe"],
    [evidence.config, capture.config, "config"],
    [evidence.fontContext, capture.fontContext, "font context"],
  ] as const) {
    if (actual.path !== expected.path || actual.sha256 !== expected.sha256) {
      throw new Error(`Native frame ${label} pin differs from the managed request`);
    }
  }
}

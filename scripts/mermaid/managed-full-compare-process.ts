import fs from "node:fs";
import path from "node:path";
import {
  type ManagedCommandResult,
  type ManagedToolPin,
  resolveManagedTool,
  validateManagedCommand,
  writeExclusive,
} from "./managed-full-compare-process-command-result";
import { spawnManagedRoute } from "./managed-full-compare-process-spawn-route";
import { fileSha256 } from "./mermaid-pair-manifest";

export {
  type ManagedCommandResult,
  type ManagedToolPin,
  writeExclusive,
} from "./managed-full-compare-process-command-result";
export function runManagedCommand(
  outputRoot: string,
  label: string,
  argv: string[],
  cwd: string,
  tool: ManagedToolPin,
): ManagedCommandResult {
  const route = validateManagedCommand(argv, tool);
  const pathSnapshot = process.env.PATH ?? "";
  const resolvedTool = resolveManagedTool(tool, pathSnapshot);
  const childEnvironment = { ...process.env, PATH: pathSnapshot };
  const normalizedArgv = [resolvedTool.name, ...argv.slice(1)];
  const logRoot = path.join(outputRoot, "logs");
  fs.mkdirSync(logRoot, { recursive: true, mode: 0o700 });
  const stdoutPath = path.join(logRoot, `${label}.stdout.raw`);
  const stderrPath = path.join(logRoot, `${label}.stderr.raw`);
  const exitPath = path.join(logRoot, `${label}.exit.json`);
  const commandPath = path.join(logRoot, `${label}.command.json`);
  writeExclusive(commandPath, {
    argv: normalizedArgv,
    cwd,
    executable: resolvedTool.name,
    resolvedExecutablePath: resolvedTool.path,
    resolvedExecutableSha256: tool.sha256,
  });
  const stdoutFd = fs.openSync(stdoutPath, "wx", 0o600);
  let stderrFd: number | null = null;
  let exitCode: number | null = null;
  let signal: NodeJS.Signals | null = null;
  let spawnError: string | null = null;
  try {
    stderrFd = fs.openSync(stderrPath, "wx", 0o600);
    const child = spawnManagedRoute(route, argv, cwd, childEnvironment, stdoutFd, stderrFd);
    exitCode = child.status;
    signal = child.signal;
    spawnError = child.error?.message ?? null;
    if (!managedToolStillMatches(tool, resolvedTool.path)) {
      spawnError = "Managed command executable changed during execution";
    }
  } catch (error) {
    spawnError = error instanceof Error ? error.message : String(error);
  } finally {
    if (stderrFd !== null) fs.closeSync(stderrFd);
    fs.closeSync(stdoutFd);
  }
  const result: ManagedCommandResult = {
    label,
    argv: normalizedArgv,
    cwd,
    stdoutPath,
    stderrPath,
    exitPath,
    exitCode,
    signal,
    spawnError,
  };
  writeExclusive(exitPath, {
    label,
    actualExitCode: exitCode,
    signal,
    spawnError,
    stdoutPath,
    stderrPath,
  });
  return result;
}
function managedToolStillMatches(tool: ManagedToolPin, resolvedPath: string): boolean {
  try {
    return fs.realpathSync(resolvedPath) === tool.path && fileSha256(resolvedPath) === tool.sha256;
  } catch {
    return false;
  }
}
export function requireCommandSuccess(result: ManagedCommandResult): void {
  if (result.spawnError !== null)
    throw new Error(`${result.label} failed to spawn: ${result.spawnError}`);
  if (result.exitCode !== 0 || result.signal !== null) {
    throw new Error(
      `${result.label} exited unsuccessfully: ${String(result.exitCode)} ${String(result.signal)}`,
    );
  }
}
export function requireScoreProcessOutcome(result: ManagedCommandResult, accepted: boolean): void {
  if (
    result.spawnError !== null ||
    result.signal !== null ||
    ![0, 1].includes(result.exitCode ?? -1)
  ) {
    requireCommandSuccess(result);
  }
  const expectedExitCode = accepted ? 0 : 1;
  if (result.exitCode !== expectedExitCode) {
    throw new Error(`${result.label} exit does not match its complete score evidence`);
  }
}
export function parseChildJson<T>(result: ManagedCommandResult, label: string): T {
  try {
    return JSON.parse(fs.readFileSync(result.stdoutPath, "utf8")) as T;
  } catch {
    throw new Error(`${label} stdout did not contain its required JSON response`);
  }
}

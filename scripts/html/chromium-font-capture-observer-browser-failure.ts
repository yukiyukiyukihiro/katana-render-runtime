import type { ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
export type ObserverBrowserObservation = {
  processId: number | null;
  actualExitCode: number | null;
  signalCode: NodeJS.Signals | null;
  stderr: string;
  stderrAvailable: boolean;
  argv: string[];
};
export class ObserverBrowserFailure extends Error {
  constructor(
    message: string,
    readonly originalFailure: unknown,
    readonly browser: ObserverBrowserObservation,
    readonly cleanupFailures: readonly string[],
  ) {
    super(message);
    this.name = "ObserverBrowserFailure";
    this.cause = originalFailure;
  }
}
export function observerLaunchArguments(sessionId: string, tracePath: string): string[] {
  if (sessionId.length === 0 || tracePath.length === 0)
    throw new Error("observer trace binding is incomplete");
  return [
    "--trace-startup=katana.font-observer",
    "--trace-startup-format=json",
    `--trace-startup-file=${tracePath}`,
    `--katana-actual-font-observer-session=${sessionId}`,
  ];
}
export function assertExecutable(executablePath: string, executableSha256: string): void {
  if (
    fs.realpathSync(executablePath) !== executablePath ||
    createHash("sha256").update(fs.readFileSync(executablePath)).digest("hex") !== executableSha256
  )
    throw new Error("observer Chrome executable physical pin differs");
}
export type ProcessExit = { code: number | null; signal: NodeJS.Signals | null };
export function monitorBrowserProcess(process: ChildProcess): {
  closed: Promise<ProcessExit>;
  stderr: () => string;
  stderrAvailable: boolean;
  failure: () => string | undefined;
} {
  const chunks: Buffer[] = [];
  let processFailure: string | undefined;
  let stderrFailure: string | undefined;
  const stderrAvailable = process.stderr !== null;
  process.stderr?.on("data", (chunk: Buffer | string) => chunks.push(Buffer.from(chunk)));
  process.stderr?.on("error", (error) => {
    stderrFailure = errorMessage(error);
  });
  process.on("error", (error) => {
    processFailure = errorMessage(error);
  });
  const closed = new Promise<ProcessExit>((resolve) => {
    process.once("close", (code, signal) => resolve({ code, signal }));
  });
  return {
    closed,
    stderr: () => Buffer.concat(chunks).toString("utf8"),
    stderrAvailable,
    failure: () => processFailure ?? stderrFailure,
  };
}
export function errorMessage(error: unknown): string {
  return error instanceof Error ? `${error.name}: ${error.message}` : String(error);
}

import type { ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import type { Browser, BrowserServer } from "playwright";
import {
  assertExecutable,
  errorMessage,
  ObserverBrowserFailure,
  type ObserverBrowserObservation,
  type ProcessExit,
} from "./chromium-font-capture-observer-browser-failure";
import { type ChromiumFontTrace, readChromiumFontTrace } from "./chromium-font-trace";
export type CaptureAttempt<T> =
  | { browser: Browser | undefined; captured: true; value: T; failure?: undefined }
  | { browser: Browser | undefined; captured: false; value?: undefined; failure: unknown };
export async function captureBrowser<T>(
  server: BrowserServer,
  process: ChildProcess,
  options: {
    executablePath: string;
    executableSha256: string;
    capture: (browser: Browser) => Promise<T>;
  },
): Promise<CaptureAttempt<T>> {
  let browser: Browser | undefined;
  try {
    if (!process.pid) throw new Error("observer Chrome process id is unavailable");
    if (!process.stderr) throw new Error("observer Chrome stderr stream is unavailable");
    if (!process.spawnfile || fs.realpathSync(process.spawnfile) !== options.executablePath)
      throw new Error("observer Chrome executable path mismatch");
    assertExecutable(process.spawnfile, options.executableSha256);
    const { chromium } = await import("playwright");
    browser = await chromium.connect(server.wsEndpoint());
    return { browser, captured: true, value: await options.capture(browser) };
  } catch (failure) {
    return { browser, captured: false, value: undefined, failure };
  }
}
export async function closeBrowser(
  server: BrowserServer,
  browser: Browser | undefined,
): Promise<string[]> {
  const failures: string[] = [];
  if (browser) {
    try {
      await browser.close();
    } catch (error) {
      failures.push(errorMessage(error));
    }
  }
  let closed = false;
  try {
    await server.close();
    closed = true;
  } catch (error) {
    failures.push(errorMessage(error));
  }
  if (!closed) {
    try {
      await server.kill();
    } catch (error) {
      failures.push(errorMessage(error));
    }
  }
  return failures;
}
export function browserObservation(
  process: ChildProcess,
  exit: ProcessExit,
  stderr: string,
  stderrAvailable: boolean,
): ObserverBrowserObservation {
  return {
    processId: process.pid ?? null,
    actualExitCode: exit.code,
    signalCode: exit.signal,
    stderr,
    stderrAvailable,
    argv: process.spawnargs.slice(),
  };
}
export function browserFailure<T>(
  attempt: CaptureAttempt<T>,
  browser: ObserverBrowserObservation,
  cleanupFailures: string[],
): ObserverBrowserFailure | undefined {
  if (
    attempt.captured &&
    cleanupFailures.length === 0 &&
    browser.actualExitCode === 0 &&
    browser.signalCode === null &&
    browser.processId !== null &&
    browser.stderrAvailable
  )
    return undefined;
  const cause = attempt.captured
    ? (cleanupFailures[0] ??
      new Error(
        `observer Chrome exited with ${browser.actualExitCode ?? browser.signalCode ?? "unknown status"}`,
      ))
    : attempt.failure;
  return new ObserverBrowserFailure(
    `observer Chrome capture failed: ${errorMessage(cause)}`,
    cause,
    browser,
    cleanupFailures,
  );
}
export function readObserverTrace(tracePath: string, sessionId: string): ChromiumFontTrace {
  const bytes = fs.readFileSync(tracePath);
  const traceSha256 = createHash("sha256").update(bytes).digest("hex");
  return readChromiumFontTrace({ tracePath, traceSha256, sessionId });
}

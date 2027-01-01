import fs from "node:fs";
import type { Browser } from "playwright";
import {
  browserFailure,
  browserObservation,
  captureBrowser,
  closeBrowser,
  readObserverTrace,
} from "./chromium-font-capture-browser-failure";
import {
  assertExecutable,
  errorMessage,
  monitorBrowserProcess,
  ObserverBrowserFailure,
  observerLaunchArguments,
} from "./chromium-font-capture-observer-browser-failure";
import type { ChromiumFontTrace } from "./chromium-font-trace";

export { browserFailure, type CaptureAttempt } from "./chromium-font-capture-browser-failure";
export {
  ObserverBrowserFailure,
  type ObserverBrowserObservation,
  observerLaunchArguments,
} from "./chromium-font-capture-observer-browser-failure";
export async function withObserverBrowser<T>(options: {
  executablePath: string;
  executableSha256: string;
  tracePath: string;
  sessionId: string;
  capture: (browser: Browser) => Promise<T>;
}): Promise<{
  value: T;
  trace: ChromiumFontTrace;
  processId: number;
  actualExitCode: number;
  stderr: string;
  argv: string[];
}> {
  const argv = observerLaunchArguments(options.sessionId, options.tracePath);
  assertExecutable(options.executablePath, options.executableSha256);
  if (fs.existsSync(options.tracePath)) throw new Error("observer trace already exists");
  const { chromium } = await import("playwright");
  const server = await chromium.launchServer({
    executablePath: options.executablePath,
    headless: true,
    args: argv,
  });
  const process = server.process();
  const monitor = monitorBrowserProcess(process);
  const attempt = await captureBrowser(server, process, options);
  const cleanupFailures = await closeBrowser(server, attempt.browser);
  const exit = await monitor.closed;
  if (monitor.failure() !== undefined) cleanupFailures.push(monitor.failure() ?? "");
  const observation = browserObservation(process, exit, monitor.stderr(), monitor.stderrAvailable);
  const failure = browserFailure(attempt, observation, cleanupFailures);
  if (failure) throw failure;
  if (!attempt.captured || observation.processId === null || observation.actualExitCode !== 0)
    throw new Error("observer browser success state is incomplete");
  try {
    assertExecutable(options.executablePath, options.executableSha256);
    const trace = readObserverTrace(options.tracePath, options.sessionId);
    return {
      value: attempt.value,
      trace,
      processId: observation.processId,
      actualExitCode: observation.actualExitCode,
      stderr: observation.stderr,
      argv: observation.argv,
    };
  } catch (error) {
    throw new ObserverBrowserFailure(
      `observer Chrome evidence validation failed: ${errorMessage(error)}`,
      error,
      observation,
      cleanupFailures,
    );
  }
}

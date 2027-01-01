import { expect } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { readChromiumFontBinding } from "./chromium-font-binding";
import { observerLaunchArguments } from "./chromium-font-capture";
import { readChromiumFontTrace } from "./chromium-font-trace";
export const sessionId = "fixture-session";
export const processId = 42;
export function event(
  name: string,
  args: Record<string, unknown>,
  pid = processId,
): Record<string, unknown> {
  return {
    cat: "katana.font-observer",
    name,
    pid,
    args: { observerSessionId: sessionId, processId: pid, processRole: "renderer", ...args },
  };
}
export function traceRejection(
  directory: string,
  name: string,
  events: readonly Record<string, unknown>[],
): string {
  const tracePath = path.join(directory, `${name}.json`);
  const trace = JSON.stringify({ traceEvents: events });
  fs.writeFileSync(tracePath, trace);
  const traceSha256 = createHash("sha256").update(trace).digest("hex");
  try {
    readChromiumFontTrace({ tracePath, traceSha256, sessionId });
  } catch (error) {
    return error instanceof Error ? error.message : String(error);
  }
  throw new Error("expected Chromium font trace rejection");
}
export function assertCaptureBinding(
  filePath: string,
  fileSha: string,
  tracePath: string,
  traceSha256: string,
): void {
  const expected = {
    conditionId: "fixture-condition",
    sourceSha256: fileSha,
    viewport: { width: 320, height: 240, scale: 1 },
    browserExecutablePath: filePath,
    browserExecutableSha256: fileSha,
    capturePath: filePath,
    captureSha256: fileSha,
  };
  const binding = {
    ...expected,
    schema: "krr-chromium-font-capture-v1",
    tracePath,
    traceSha256,
    sessionId,
    argv: [filePath, ...observerLaunchArguments(sessionId, tracePath)],
    processId,
    actualExitCode: 0,
  };
  expect(readChromiumFontBinding(binding, expected).instances).toHaveLength(1);
  for (const mutation of [
    { conditionId: "other-condition" },
    { sourceSha256: "b".repeat(64) },
    { viewport: { ...expected.viewport, scale: 2 } },
    { actualExitCode: 1 },
    { processId: 0 },
    { traceSha256: "b".repeat(64) },
    { argv: binding.argv.slice(0, -1) },
    { unexpected: true },
  ])
    expect(() => readChromiumFontBinding({ ...binding, ...mutation }, expected)).toThrow();
}

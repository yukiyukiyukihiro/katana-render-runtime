import path from "node:path";
import type { PerformanceHistory, PerformanceHistoryRecord } from "./performance-history";
import {
  addV4Record,
  root,
  validMemoryPolicyV4,
} from "./performance-history-fixture-invalid-memory-policy-changes";
export function addV6Record(history: PerformanceHistory): PerformanceHistoryRecord {
  const record = addV4Record(history);
  record.id = "html-memory-v6-record";
  record.memoryPolicy = { ...validMemoryPolicyV4(record), version: "html-memory-v6" };
  return record;
}
export function runHistoryCli(args: string[]): ReturnType<typeof Bun.spawnSync> {
  return Bun.spawnSync(["bun", path.join(import.meta.dir, "performance-history-cli.ts"), ...args], {
    cwd: root,
    stdout: "pipe",
    stderr: "pipe",
  });
}
export function outputText(
  output: ReturnType<typeof Bun.spawnSync>["stdout"] | ReturnType<typeof Bun.spawnSync>["stderr"],
  stream: string,
): string {
  if (output === undefined) throw new Error(`${stream} was not captured`);
  return output.toString();
}

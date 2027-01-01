import type { JsonInput, JsonObject } from "./raster-json-input";
import type { RasterEndpoint, RasterRole } from "./raster-production-binding";
export interface BrowserObservationRequest {
  role: RasterRole;
  attempt: string;
  nonce: string;
  observerPython: string;
}
export interface ObservedBrowserIdentity {
  endpoint: RasterEndpoint;
  observationPath: string;
  pid: number;
  startIdentity: string;
  producerPid: number;
  producerStartIdentity: string;
  parentChain: Array<{ pid: number; startIdentity: string }>;
  argv: string[];
}
export function uniqueOwnBrowserPid(response: JsonInput): number {
  const root = object(response);
  if (!Array.isArray(root.processInfo))
    throw new Error("Own browser CDP process inventory is missing");
  const rows = root.processInfo.map(object).filter((row) => row.type === "browser");
  if (rows.length !== 1) throw new Error("Own browser CDP must identify exactly one browser PID");
  return pid(rows[0]?.id);
}
export function object(value: JsonInput): JsonObject {
  if (value === null || typeof value !== "object" || Array.isArray(value))
    throw new Error("Invalid browser observation record");
  return value as JsonObject;
}
export function pid(value: JsonInput): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value <= 0)
    throw new Error("Invalid observed PID");
  return value;
}

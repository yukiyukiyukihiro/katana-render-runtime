import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { JsonInput, JsonObject } from "./raster-json-input";
import type {
  RasterBindingRow,
  RasterEndpoint,
  RasterFileIdentity,
  TrustedRasterInput,
} from "./raster-production-binding";
export const RAW_VIEWPORT_POLICY = "raw-svg-viewbox-viewport-before-assignment-v1";
export type DirectoryStamp = {
  path: string;
  dev: RasterFileIdentity["dev"];
  ino: RasterFileIdentity["ino"];
  mode: number;
  size: number;
  mtimeNs: string;
  ctimeNs: string;
};
export interface RoleBinding {
  receiptBytes: Buffer;
  trusted: TrustedRasterInput;
  endpoints: RasterEndpoint[];
  manifests: Array<{ slug: string; sha256: string }>;
  observations: Pick<RasterBindingRow, "slug" | "loadedSvgSha256" | "capture">[];
}
export function object(value: JsonInput, label: string): JsonObject {
  if (value === null || typeof value !== "object" || Array.isArray(value))
    throw new Error(`Invalid ${label}`);
  return value as JsonObject;
}
export function keys(value: JsonObject, expected: string[]) {
  if (!isDeepStrictEqual(Object.keys(value).sort(), [...expected].sort()))
    throw new Error("Unexpected raster binding fields");
}
export function text(value: JsonInput): string {
  if (typeof value !== "string" || value.length === 0)
    throw new Error("Missing raster binding text");
  return value;
}
export function absolute(value: JsonInput): string {
  const result = text(value);
  if (!path.isAbsolute(result) || path.resolve(result) !== result)
    throw new Error("Absolute normalized raster input path required");
  return result;
}
export function digest(value: JsonInput): string {
  const result = text(value);
  if (!/^[0-9a-f]{64}$/.test(result)) throw new Error("Raster expected SHA256 required");
  return result;
}
export interface RasterRoleConfigInput {
  receiptPath: string;
  receiptSha256: string;
  processEvidencePath: string;
  processEvidenceSha256: string;
  pairDirectory: string;
}

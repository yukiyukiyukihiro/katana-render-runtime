import { createHash } from "node:crypto";
import type { JsonValue } from "./mermaid-pair-manifest";
import type { JsonInput, JsonObject } from "./raster-json-input";
export type RasterRole = "official" | "candidate";
export type RasterIdentityInteger = number | string;
export interface RasterFileIdentity {
  path: string;
  canonical: string;
  sha256: string;
  size: number;
  dev: RasterIdentityInteger;
  ino: RasterIdentityInteger;
  mode: number;
}
export interface RasterEndpoint {
  name: string;
  kind: "producer" | "browser" | "playwright" | "lock" | "runtime" | "font" | "config";
  version: string;
  before: RasterFileIdentity;
  end: RasterFileIdentity;
}
export interface RasterCaptureState {
  domSha256Before: string;
  domSha256After: string;
  svg: {
    policy: "browser-domparser-html-svg-outerhtml-v1";
    inputSha256: string;
    expectedDomSha256: string;
    assignedDomSha256: string;
    beforeDomSha256: string;
    endDomSha256: string;
  };
  bounds: { x: number; y: number; width: number; height: number };
  viewport: { width: number; height: number };
  deviceScaleFactor: number;
  theme: string;
  resized: boolean;
  fontsReady: true;
  imagesDecoded: true;
}
export interface RasterBindingRow {
  slug: string;
  sourceSvgSha256: string;
  renderedSvgSha256: string;
  loadedSvgSha256: string;
  rawSvgSha256: string;
  stageSvgSha256: string;
  canonicalSourceSha256: string;
  provenanceSha256: string;
  pngSha256: string;
  publishedPngSha256: string;
  png: { width: number; height: number };
  configSha256: string;
  capture: RasterCaptureState;
}
export interface RasterProductionReceipt {
  schema: "katana-mermaid-raster-production-v1";
  diagnosticOnly: true;
  accepted: false;
  producerSucceeded: true;
  role: RasterRole;
  attempt: string;
  nonce: string;
  inventory: string[];
  endpoints: RasterEndpoint[];
  rows: RasterBindingRow[];
}
export interface TrustedRasterInput {
  receiptSha256: string;
  role: RasterRole;
  attempt: string;
  nonce: string;
  inventory: string[];
}
export interface RasterPairObservation {
  slug: string;
  role: RasterRole;
  sourceSvg: Buffer;
  renderedSvg: Buffer;
  png: Buffer;
  publishedPng: Buffer;
  pngDimensions: { width: number; height: number };
  config: JsonValue;
  manifest: Pick<
    RasterBindingRow,
    "sourceSvgSha256" | "renderedSvgSha256" | "pngSha256" | "configSha256"
  >;
  rawSvgSha256: string;
  stageSvgSha256: string;
  canonicalSourceSha256: string;
  provenanceSha256: string;
  loadedSvgSha256: string;
  capture: RasterCaptureState;
}
export function rasterSha256(bytes: Buffer): string {
  return createHash("sha256").update(bytes).digest("hex");
}
export function record(value: JsonInput, keys: string[], label: string): JsonObject {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new Error(`Invalid ${label}: object required`);
  }
  const result = value as JsonObject;
  if (Object.keys(result).sort().join("\0") !== [...keys].sort().join("\0")) {
    throw new Error(`Invalid ${label}: exact fields required`);
  }
  return result;
}
export function text(value: JsonInput, label: string): string {
  if (typeof value !== "string" || value.trim() === "") throw new Error(`Invalid ${label}`);
  return value;
}
export function digest(value: JsonInput): string {
  const result = text(value, "digest");
  if (!/^[a-f0-9]{64}$/.test(result)) throw new Error("Invalid digest");
  return result;
}
export function number(value: JsonInput, minimum: number): number {
  if (typeof value !== "number" || !Number.isFinite(value) || value < minimum) {
    throw new Error("Invalid capture number");
  }
  return value;
}

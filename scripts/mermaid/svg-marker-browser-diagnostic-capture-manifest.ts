import fs from "node:fs";
import path from "node:path";
import {
  type CaptureManifest,
  captureManifestSchema,
  type MarkerInventory,
  type NativePixel,
} from "./svg-marker-browser-diagnostic-native-case";
import { type Rgba, sha256 } from "./svg-marker-image";
import type { NativeFailureArtifact } from "./svg-marker-native-artifact";
export function parseCaptureManifest(
  value: unknown,
  inventory: MarkerInventory,
  inventorySha256: string,
): CaptureManifest {
  let manifest: CaptureManifest;
  try {
    manifest = captureManifestSchema.parse(value);
  } catch {
    throw new Error("capture manifest schema is invalid");
  }
  if (manifest.inventorySha256 !== inventorySha256) {
    throw new Error("capture manifest does not match the fixed inventory");
  }
  if (manifest.captures.length !== inventory.cases.length) {
    throw new Error("capture set is incomplete");
  }
  manifest.captures.forEach((entry, index) => {
    const expected = inventory.cases[index];
    if (
      !expected ||
      entry.input !== expected.input ||
      entry.inputSha256 !== expected.inputSha256 ||
      entry.upstreamPngSha256 !== expected.upstreamPngSha256 ||
      entry.requestedWidth !== expected.requestedWidth ||
      entry.requestedHeight !== expected.requestedHeight ||
      entry.png.path !== `${String(index).padStart(2, "0")}.png`
    ) {
      throw new Error("capture entry differs from its inventory pin");
    }
  });
  return manifest;
}
export function digest(bytes: Uint8Array): string {
  return sha256(bytes);
}
export function category(input: string): "context" | "marker" | "overflow" {
  const value = input.split("/")[2];
  if (value === "context" || value === "marker" || value === "overflow") return value;
  throw new Error("marker fixture category is invalid");
}
export function inventoryCategories(inventory: MarkerInventory): Record<string, number> {
  const counts = { context: 0, marker: 0, overflow: 0 };
  for (const entry of inventory.cases) counts[category(entry.input)] += 1;
  if (counts.context !== 3 || counts.marker !== 44 || counts.overflow !== 1) {
    throw new Error("marker inventory category counts differ");
  }
  return counts;
}
export function resolvePinnedCapturePath(captureRoot: string, capturePath: string): string {
  if (!/^\d{2}\.png$/u.test(capturePath)) throw new Error("capture PNG path is invalid");
  const file = path.join(captureRoot, capturePath);
  try {
    if (fs.realpathSync(file) !== file || !fs.statSync(file).isFile()) {
      throw new Error("capture PNG is not canonical");
    }
    return file;
  } catch {
    throw new Error("capture PNG is missing or does not match its pin");
  }
}
export interface SvgMarkerBrowserDiagnosticOptions {
  repoRoot: string;
  nativeStderrPath: string;
  captureManifestPath: string;
  nativeFailureRoot?: string;
}
export interface DiagnosticSample extends NativePixel {
  browser: Rgba;
  actualMatchesBrowser: boolean;
  expectedMatchesBrowser: boolean;
  nativeFailureArtifact?: Rgba;
  actualMatchesNativeFailureArtifact?: boolean;
}
export interface DiagnosticCase {
  input: string;
  requestedWidth: number;
  requestedHeight: number;
  category: "context" | "marker" | "overflow";
  inputSha256: string;
  upstreamPngSha256: string;
  browserPngSha256: string;
  nativeFailurePngObservedSha256?: string;
  nativeFailureMetadataDifferentPixels?: number;
  nativeFailureVsReferenceDifferingPixels?: number;
  nativeFailureVsBrowserDifferingPixels?: number;
  nativeFailureMatchedLoggedSamples?: number;
  nativeFailureMismatchedLoggedSamples?: number;
  nativeLoggedSampleCount: number;
  nativeBrowserMatchedSamples: number;
  nativeBrowserMismatchedSamples: number;
  browserUpstreamDifferingPixels: number;
  samples: DiagnosticSample[];
}
export interface DiagnosticInputs {
  fixtureRoot: string;
  inventory: MarkerInventory;
  categoryCounts: Record<string, number>;
  manifest: CaptureManifest;
  nativeByInput: Map<string, NativePixel[]>;
  nativeFailureArtifacts: Map<string, NativeFailureArtifact> | undefined;
  captureRoot: string;
}
export interface CaseImages {
  upstream: Uint8Array;
  browser: Uint8Array;
}
export interface NativeFailureComparison {
  vsReference: number;
  vsBrowser: number;
}
export interface DiagnosticTotals {
  nativeFailureVsReferencePixels: number;
  nativeFailureVsBrowserPixels: number;
  nativeFailureMatchedLoggedSamples: number;
  nativeFailureMismatchedLoggedSamples: number;
}

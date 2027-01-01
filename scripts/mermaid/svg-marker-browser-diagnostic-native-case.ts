import path from "node:path";
import { z } from "zod";
import type { parseMarkerInventory } from "./svg-marker-browser-capture";
import { pixelsDiffer } from "./svg-marker-image";
export const WIDTH = 300;
const MAX_HEIGHT = 300;
export const INVENTORY_RELATIVE =
  "tests/fixtures/svg-engine/browser-corrections/marker/capture-cases.json";
export const FIXTURE_RELATIVE = "tests/fixtures/svg-engine/upstream/resvg/tests";
const sha = z.string().regex(/^[a-f0-9]{64}$/);
const byte = z.number().int().min(0).max(255);
const rgba = z.tuple([byte, byte, byte, byte]);
const relativeSvg = z.string().regex(/^tests\/painting\/(?:context|marker|overflow)\/[^/]+\.svg$/);
const diagnosticPixel = z.strictObject({
  x: z
    .number()
    .int()
    .min(0)
    .max(WIDTH - 1),
  y: z
    .number()
    .int()
    .min(0)
    .max(MAX_HEIGHT - 1),
  actual: rgba,
  expected: rgba,
});
const capture = z.strictObject({
  input: relativeSvg,
  inputSha256: sha,
  upstreamPngSha256: sha,
  requestedWidth: z.literal(WIDTH),
  requestedHeight: z.number().int().positive().max(MAX_HEIGHT),
  png: z.strictObject({ path: z.string(), sha256: sha }),
  resources: z.array(z.strictObject({ path: z.string(), sha256: sha })),
  font: z.strictObject({ path: z.string(), sha256: sha }),
});
export const captureManifestSchema = z.strictObject({
  schema: z.literal("krr-svg-marker-browser-capture-v1"),
  diagnosticOnly: z.literal(true),
  requestedWidth: z.literal(WIDTH),
  inventorySha256: sha,
  browserVersion: z.string().min(1),
  tool: z.strictObject({ executable: z.string().min(1), sha256: sha }),
  captures: z.array(capture).length(48),
});
export type MarkerInventory = ReturnType<typeof parseMarkerInventory>;
export type MarkerInput = MarkerInventory["cases"][number];
export type CaptureManifest = z.infer<typeof captureManifestSchema>;
export type NativePixel = z.infer<typeof diagnosticPixel>;
export interface NativeDiagnosticCase {
  input: string;
  samples: NativePixel[];
}
export function appendNativePixel(line: string, pending: NativePixel[]): void {
  if (!line.includes("pixel (") || !line.includes("differs:")) return;
  pending.push(parsePixelLine(line));
  if (pending.length > 8) throw new Error("too many logged native pixels");
}
export function nativeAssertionPath(line: string): string | undefined {
  return line.match(/assertion `left == right` failed: upstream fixture (.+)$/u)?.[1];
}
export function validateNativeSamples(
  samples: readonly NativePixel[],
  width: number,
  height: number,
): void {
  const positions = samples.map(({ x, y }) => `${x},${y}`);
  const hasDuplicatePosition = new Set(positions).size !== samples.length;
  const hasMatchingPixel = samples.some(({ actual, expected }) => !pixelsDiffer(actual, expected));
  const hasOutOfBoundsPixel = samples.some(({ x, y }) => x >= width || y >= height);
  if (hasDuplicatePosition || hasMatchingPixel || hasOutOfBoundsPixel) {
    throw new Error("native pixel diagnostics are duplicated, matching, or outside case bounds");
  }
}
function parsePixelLine(line: string): NativePixel {
  const match = line.match(
    /pixel \((\d+),(\d+)\) differs: actual=Some\(\[(\d+), (\d+), (\d+), (\d+)\]\) expected=Some\(\[(\d+), (\d+), (\d+), (\d+)\]\)/u,
  );
  if (!match) throw new Error("native pixel diagnostic is malformed or incomplete");
  const values = match.slice(1).map(Number);
  try {
    return diagnosticPixel.parse({
      x: values[0],
      y: values[1],
      actual: values.slice(2, 6),
      expected: values.slice(6, 10),
    });
  } catch {
    throw new Error("native pixel diagnostic is outside the supported RGBA8 bounds");
  }
}
export function normalizeFixturePath(value: string, crateRoot: string): string {
  if (!value || value.includes("\\") || value.includes("\0")) {
    throw new Error("native fixture path is invalid");
  }
  const fixtureRoot = path.resolve(path.resolve(crateRoot, "../.."), FIXTURE_RELATIVE);
  const resolved = path.isAbsolute(value) ? path.resolve(value) : path.resolve(crateRoot, value);
  const relative = path.relative(fixtureRoot, resolved);
  if (relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative) || relative === "..") {
    throw new Error("native fixture path escapes the upstream fixture root");
  }
  return relative.split(path.sep).join("/");
}

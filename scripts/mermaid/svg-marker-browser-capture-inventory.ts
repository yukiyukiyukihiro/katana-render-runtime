import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { Page } from "playwright";
import { z } from "zod";
export const WIDTH = 300;
export const VIEWPORT_HEIGHT = 300;
export const ORIGIN = "http://krr-marker.invalid";
export const ROOT = path.resolve("tests/fixtures/svg-engine/upstream/resvg/tests");
export const INVENTORY = path.resolve(
  "tests/fixtures/svg-engine/browser-corrections/marker/capture-cases.json",
);
const sha = z.string().regex(/^[a-f0-9]{64}$/);
const item = z.strictObject({
  input: z.string(),
  inputSha256: sha,
  upstreamPngSha256: sha,
  requestedWidth: z.literal(WIDTH),
  requestedHeight: z.number().int().positive().max(VIEWPORT_HEIGHT),
});
const inventory = z.strictObject({
  schema: z.literal("krr-svg-marker-capture-cases-v1"),
  requestedWidth: z.literal(WIDTH),
  cases: z.array(item).length(48),
});
export type CaptureCase = z.infer<typeof item>;
export type Pin = { path: string; sha256: string };
export const hash = (data: Uint8Array) => createHash("sha256").update(data).digest("hex");
export function fixturePath(root: string, relative: string): string {
  if (
    !relative ||
    path.isAbsolute(relative) ||
    relative.includes("\\") ||
    relative.split("/").some((part) => !part || part === "." || part === "..")
  ) {
    throw new Error("invalid fixture path");
  }
  const file = path.resolve(root, relative);
  if (
    !file.startsWith(`${root}${path.sep}`) ||
    fs.realpathSync(file) !== file ||
    !fs.statSync(file).isFile()
  ) {
    throw new Error("fixture path escapes root or is not a regular file");
  }
  return file;
}
export function parseMarkerInventory(value: unknown): z.infer<typeof inventory> {
  const parsed = inventory.parse(value);
  const names = parsed.cases.map((entry) => entry.input);
  if (
    new Set(names).size !== names.length ||
    names.some((name) => !name.startsWith("tests/painting/") || !name.endsWith(".svg"))
  ) {
    throw new Error("invalid marker capture inventory paths");
  }
  if (
    parsed.cases.some(
      (entry) =>
        entry.requestedHeight !==
        (entry.input === "tests/painting/marker/percent-values.svg" ? 150 : 300),
    ) ||
    !names.includes("tests/painting/marker/percent-values.svg")
  ) {
    throw new Error("invalid marker capture inventory dimensions");
  }
  return parsed;
}
export async function captureSizedSvg(page: Page, width: number, height: number): Promise<Buffer> {
  const aspectMatches = await page.locator("#diagram > svg").evaluate(
    (svg, dimensions) => {
      if (!(svg instanceof SVGSVGElement)) return false;
      const viewBox = svg.viewBox.baseVal;
      return (
        viewBox.width > 0 &&
        viewBox.height > 0 &&
        dimensions.width * viewBox.height === dimensions.height * viewBox.width
      );
    },
    { width, height },
  );
  if (!aspectMatches) throw new Error("SVG viewBox aspect differs from requested dimensions");
  const box = await page.locator("#diagram > svg").boundingBox();
  if (!box || box.width !== width || box.height !== height) throw new Error("SVG viewport differs");
  const png = await page.locator("#diagram").screenshot({ omitBackground: true });
  if (png.readUInt32BE(16) !== width || png.readUInt32BE(20) !== height)
    throw new Error("PNG dimensions differ from requested dimensions");
  return png;
}

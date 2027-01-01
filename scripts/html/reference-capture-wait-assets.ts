import { spawnSync } from "node:child_process";
import type { Page } from "playwright";
import {
  assertExpectedInputSha,
  type BrowserMetadata,
  type CaptureOptions,
  type ImageFailurePolicy,
  type ImageSize,
  parseMetricOutput,
} from "./reference-capture-options";
export function assertExactlyOneReportedInputSha(output: string, expected: string): string {
  const matches = [...output.matchAll(/source_sha256=([0-9a-f]{64})\b/gi)];
  const actual = matches[0]?.[1]?.toLowerCase();
  if (matches.length !== 1 || actual === undefined) {
    throw new Error("KRR probe did not report exactly one source SHA");
  }
  assertExpectedInputSha(expected, actual);
  return actual;
}
export function assertNoFailedAssets(failedAssets: string[]): void {
  if (failedAssets.length > 0) {
    throw new Error(`HTML asset loading failed: ${failedAssets.join(", ")}`);
  }
}
export function collectFailedAssetResponses(page: Page, failedResponses: string[]): void {
  page.on("response", (response) => {
    if (
      response.status() >= 400 &&
      /\.(?:css|gif|ico|jpe?g|png|svg|ttf|otf|woff2?)(?:\?|$)/i.test(response.url())
    ) {
      failedResponses.push(`${response.status()} ${response.url()}`);
    }
  });
}
export function failedAssetUrls(
  assets: {
    images: Array<{ currentSrc: string; complete: boolean; naturalWidth: number }>;
    fonts: string[];
  },
  imagePolicy: ImageFailurePolicy = "complete",
): string[] {
  return [
    ...assets.images
      .filter(
        (image) =>
          image.currentSrc.length > 0 &&
          (image.naturalWidth === 0 || (imagePolicy === "complete" && !image.complete)),
      )
      .map((image) => image.currentSrc),
    ...assets.fonts,
  ];
}
export async function waitForAssets(
  page: Page,
  failedResponses: string[],
  imagePolicy: ImageFailurePolicy = "complete",
): Promise<void> {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(
      Array.from(document.images).map(async (image) => {
        if (image.complete) return;
        await new Promise<void>((resolve) => {
          image.addEventListener("load", () => resolve(), { once: true });
          image.addEventListener("error", () => resolve(), { once: true });
        });
      }),
    );
  });
  const failedAssets = await page.evaluate(() => {
    const images = Array.from(document.images).map((image) => ({
      currentSrc: image.currentSrc,
      complete: image.complete,
      naturalWidth: image.naturalWidth,
    }));
    const failedFonts = Array.from(document.fonts)
      .filter((font) => font.status === "error")
      .map((font) => font.family);
    return { images, fonts: failedFonts };
  });
  failedResponses.push(...failedAssetUrls(failedAssets, imagePolicy));
  assertNoFailedAssets(failedResponses);
}
export function identify(pathname: string): ImageSize {
  const result = spawnSync("magick", ["identify", "-format", "%w %h", pathname]);
  if (result.status !== 0) throw new Error(`ImageMagick identify failed for ${pathname}`);
  const dimensions = new TextDecoder()
    .decode(result.stdout ?? new Uint8Array())
    .trim()
    .split(/\s+/)
    .map(Number);
  const width = dimensions.at(0);
  const height = dimensions.at(1);
  if (
    width === undefined ||
    height === undefined ||
    !Number.isFinite(width) ||
    !Number.isFinite(height)
  ) {
    throw new Error(`Invalid image dimensions for ${pathname}`);
  }
  return { width, height };
}
export function compare(metric: string, left: string, right: string): number {
  const result = spawnSync("magick", ["compare", "-metric", metric, left, right, "null:"]);
  if (result.status !== 0 && result.status !== 1) {
    throw new Error(
      `ImageMagick compare failed (${metric}): ${new TextDecoder().decode(
        result.stderr ?? new Uint8Array(),
      )}`,
    );
  }
  return parseMetricOutput(
    `${new TextDecoder().decode(result.stderr ?? new Uint8Array())}${new TextDecoder().decode(
      result.stdout ?? new Uint8Array(),
    )}`,
  );
}
export function writeDiff(left: string, right: string, output: string): void {
  const result = spawnSync("magick", ["compare", "-compose", "difference", left, right, output]);
  if (result.status !== 0 && result.status !== 1) {
    throw new Error(
      `ImageMagick diff failed: ${new TextDecoder().decode(result.stderr ?? new Uint8Array())}`,
    );
  }
}
export interface CaptureBrowser {
  capture(options: CaptureOptions): Promise<BrowserMetadata & { capturePath: string }>;
  close(): Promise<void>;
}

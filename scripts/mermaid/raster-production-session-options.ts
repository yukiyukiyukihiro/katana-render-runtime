import type { RasterEndpoint, RasterRole } from "./raster-production-binding";
export interface RasterProductionSessionOptions {
  role: RasterRole;
  attempt: string;
  nonce: string;
  inventory: string[];
  outputDir: string;
  observerPython: string;
  endpoints: Array<{
    name: string;
    kind: Exclude<RasterEndpoint["kind"], "browser">;
    version: string;
    path: string;
  }>;
}
export function assertScreenshotPublishedBytes(
  screenshot: Buffer,
  attemptPng: Buffer,
  publishedPng: Buffer,
) {
  if (
    !Buffer.isBuffer(screenshot) ||
    !screenshot.equals(attemptPng) ||
    !screenshot.equals(publishedPng)
  ) {
    throw new Error("Screenshot Buffer, attempt PNG and published PNG differ");
  }
}

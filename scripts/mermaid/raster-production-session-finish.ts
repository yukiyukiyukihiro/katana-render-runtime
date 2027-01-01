import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { MermaidPairManifest } from "./mermaid-pair-manifest";
import type { ObservedBrowserIdentity } from "./raster-browser-observation";
import { physicalFileIdentity } from "./raster-comparison-binding";
import {
  createRasterProductionReceipt,
  type RasterBindingRow,
  type RasterCaptureState,
  type RasterEndpoint,
  type RasterFileIdentity,
  rasterCaptureContext,
  rasterSha256,
} from "./raster-production-binding";
import { pin, pinAssets } from "./raster-production-session-config";
import {
  assertScreenshotPublishedBytes,
  type RasterProductionSessionOptions,
} from "./raster-production-session-options";
export function recordPublishedPair(
  ctxBrowserBefore: ObservedBrowserIdentity | null,
  ctxBrowserEnd: ObservedBrowserIdentity | null,
  ctxClosed: boolean,
  ctxOptions: RasterProductionSessionOptions,
  ctxRows: RasterBindingRow[],
  ctxFiles: Map<string, RasterFileIdentity>,
  input: {
    manifest: MermaidPairManifest;
    sourceSvg: Buffer;
    renderedSvg: Buffer;
    screenshot: Buffer;
    attemptPng: Buffer;
    publishedPng: Buffer;
    capture: RasterCaptureState;
    rawSvgSha256: string;
    canonicalSourceSha256: string;
  },
) {
  if (ctxBrowserBefore === null || ctxBrowserEnd !== null || ctxClosed)
    throw new Error("Raster capture has no live observed browser");
  const { manifest } = input;
  if (manifest.role !== ctxOptions.role || ctxOptions.inventory[ctxRows.length] !== manifest.slug) {
    throw new Error("Raster publication exact order/role differs");
  }
  assertScreenshotPublishedBytes(input.screenshot, input.attemptPng, input.publishedPng);
  rasterCaptureContext(manifest.config, input.capture);
  const source = rasterSha256(input.sourceSvg),
    rendered = rasterSha256(input.renderedSvg),
    loaded = input.capture.svg.inputSha256;
  if (
    source !== rendered ||
    source !== loaded ||
    source !== manifest.sourceSvgSha256 ||
    rendered !== manifest.renderedSvgSha256 ||
    rasterSha256(input.screenshot) !== manifest.pngSha256
  )
    throw new Error("Actual raster SVG/PNG differs from published pair");
  pinAssets(ctxFiles, manifest.runtimeAssets);
  for (const extension of ["svg", "rendered.svg", "png", "pair.json"])
    pin(ctxFiles, path.join(ctxOptions.outputDir, `${manifest.slug}.${extension}`));
  ctxRows.push({
    slug: manifest.slug,
    sourceSvgSha256: source,
    renderedSvgSha256: rendered,
    loadedSvgSha256: loaded,
    rawSvgSha256: input.rawSvgSha256,
    stageSvgSha256: rendered,
    canonicalSourceSha256: input.canonicalSourceSha256,
    provenanceSha256: manifest.provenance.sha256,
    pngSha256: manifest.pngSha256,
    publishedPngSha256: rasterSha256(input.publishedPng),
    png: manifest.png,
    configSha256: manifest.configSha256,
    capture: input.capture,
  });
}
export function finish(
  ctxClosed: boolean,
  ctxBrowserBefore: ObservedBrowserIdentity | null,
  ctxBrowserEnd: ObservedBrowserIdentity | null,
  ctxRows: RasterBindingRow[],
  ctxOptions: RasterProductionSessionOptions,
  ctxFiles: Map<string, RasterFileIdentity>,
  ctxEndpoints: RasterEndpoint[],
) {
  if (
    !ctxClosed ||
    ctxBrowserBefore === null ||
    ctxBrowserEnd === null ||
    !isDeepStrictEqual(
      ctxRows.map((row) => row.slug),
      ctxOptions.inventory,
    )
  ) {
    throw new Error(
      "Raster receipt cannot be issued without complete actual browser/capture closure",
    );
  }
  for (const [filePath, before] of ctxFiles) {
    if (!isDeepStrictEqual(before, physicalFileIdentity(filePath)))
      throw new Error(`Raster source/tool/published input changed: ${filePath}`);
  }
  const browser = ctxBrowserBefore.endpoint;
  const observedFiles: RasterEndpoint[] = [...ctxFiles]
    .filter(
      ([filePath]) =>
        !ctxEndpoints.some((row) => row.before.path === filePath) &&
        browser.before.path !== filePath,
    )
    .map(([filePath, before], index) => ({
      name: `observed-physical-file-${index}`,
      kind: "config",
      version: "physical-observation-v1",
      before,
      end: physicalFileIdentity(filePath),
    }));
  const endpoints = [
    ...ctxEndpoints.map((row) => ({ ...row, end: physicalFileIdentity(row.end.path) })),
    browser,
    ...observedFiles,
  ];
  const bytes = createRasterProductionReceipt({
    schema: "katana-mermaid-raster-production-v1",
    diagnosticOnly: true,
    accepted: false,
    producerSucceeded: true,
    role: ctxOptions.role,
    attempt: ctxOptions.attempt,
    nonce: ctxOptions.nonce,
    inventory: ctxOptions.inventory,
    endpoints,
    rows: ctxRows,
  });
  const receiptPath = path.join(ctxOptions.attempt, "raster-production-receipt.json");
  fs.writeFileSync(receiptPath, bytes, { flag: "wx" });
  // 期待SHAやtrusted comparison configは発行しない。終了後の外部orchestrationが独立に固定する。
  return receiptPath;
}

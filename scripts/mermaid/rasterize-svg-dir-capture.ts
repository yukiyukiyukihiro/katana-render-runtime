import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { DiagramTheme } from "./diagram_theme";
import type { Fixture } from "./diagram_update_fixtures";
import { fileSha256, publishMermaidPair, sha256 } from "./mermaid-pair-manifest";
import type { VerifiedNativeRenderBinding } from "./native-render-provenance";
import type { BrowserHandle, FontReadyDocument, PageHandle } from "./official-renderer-types";
import {
  assignStrictSvg,
  closeCaptureObservation,
  observeCaptureSnapshot,
  prepareStrictSvgCapture,
  resizeSvgCapture,
} from "./raster-capture-observation";
import type { CliParsedOptions } from "./rasterize-svg-dir-cli-parsed-options";
import { pairConfig } from "./rasterize-svg-dir-pair-config";
import {
  baseHtml,
  currentBrowser,
  installSourceFonts,
  requireRasterSession,
  runtimeAssetPaths,
  SvgExternalImages,
} from "./rasterize-svg-dir-raster-capture-html";
export async function rasterize(
  ctxBrowser: BrowserHandle | null,
  ctxTheme: DiagramTheme,
  ctxOptions: CliParsedOptions,
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  fileName: string,
  sourceSvg: string,
  renderedSvgInput: string,
  fixture: Fixture | undefined,
) {
  const page = await currentBrowser(ctxBrowser).newPage({
    viewport: { width: 1520, height: 845 },
    deviceScaleFactor: 1,
  });
  try {
    await page.setContent(baseHtml(ctxTheme), { waitUntil: "load" });
    await capture(
      ctxOptions,
      ctxNativeBindings,
      ctxTheme,
      page,
      fileName,
      sourceSvg,
      renderedSvgInput,
      fixture,
    );
    console.log(`rasterized ${fileName}`);
  } finally {
    await page.close();
  }
}
async function capture(
  ctxOptions: CliParsedOptions,
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  ctxTheme: DiagramTheme,
  page: PageHandle,
  fileName: string,
  sourceSvg: string,
  svg: string,
  fixture: Fixture | undefined,
) {
  const preparedViewport =
    ctxOptions.referenceMode === "strictVendorOriginal"
      ? await prepareStrictSvgCapture(page, svg)
      : null;
  if (ctxOptions.referenceMode !== "strictVendorOriginal") {
    await installSourceFonts(page, sourceSvg);
  }
  const loadedSvg =
    ctxOptions.referenceMode === "strictVendorOriginal" ? await assignStrictSvg(page, svg) : null;
  if (loadedSvg === null) {
    await page.evaluate((value) => {
      const diagramElement = document.getElementById("diagram");
      if (diagramElement === null) throw new Error("Missing diagram container");
      diagramElement.innerHTML = value;
    }, svg);
  }
  await resizeSvgCapture(
    page,
    ctxOptions.referenceMode === "strictVendorOriginal",
    "strictViewBox",
  );
  await SvgExternalImages.waitUntilReady(page);
  await page.evaluate(() => (document as FontReadyDocument).fonts.ready);
  const attemptDir = fs.mkdtempSync(
    path.join(ctxOptions.outputDir, `.capture-${path.basename(fileName, ".svg")}-${randomUUID()}-`),
  );
  const pngPath = path.join(attemptDir, `${path.basename(fileName, ".svg")}.png`);
  let published = false;
  try {
    const strict = ctxOptions.referenceMode === "strictVendorOriginal";
    const before = strict ? await observeCaptureSnapshot(page) : null;
    const screenshot = await page.locator("#capture").screenshot({
      path: pngPath,
      omitBackground: false,
    });
    const after = strict ? await observeCaptureSnapshot(page) : null;
    const sourceSvgBytes = Buffer.from(sourceSvg, "utf8");
    const usedSvg = Buffer.from(svg, "utf8");
    const assetPaths = runtimeAssetPaths();
    const runtimeAssets = assetPaths.map((assetPath) => ({
      path: path.relative(process.cwd(), assetPath),
      sha256: fileSha256(assetPath),
    }));
    const config = pairConfig(
      ctxOptions,
      ctxNativeBindings,
      ctxTheme,
      fixture,
      svg,
      preparedViewport,
    );
    const provenanceDocument = { config, runtimeAssets };
    const serializedProvenance = Buffer.from(JSON.stringify(provenanceDocument));
    const manifest = publishMermaidPair({
      directory: ctxOptions.outputDir,
      attemptDirectory: attemptDir,
      slug: path.basename(fileName, ".svg"),
      role: "candidate",
      sourceSvg: sourceSvgBytes,
      renderedSvg: usedSvg,
      png: screenshot,
      provenance: {
        path: "embedded:rasterize-svg-dir",
        sha256: sha256(serializedProvenance),
        document: provenanceDocument,
      },
      config,
      runtimeAssets,
    });
    if (strict) {
      if (
        before === null ||
        after === null ||
        loadedSvg === null ||
        fixture?.canonicalSource === undefined
      )
        throw new Error("Actual candidate capture/source observation missing");
      requireRasterSession(ctxOptions).recordPublishedPair({
        manifest,
        sourceSvg: sourceSvgBytes,
        renderedSvg: usedSvg,
        screenshot,
        attemptPng: fs.readFileSync(pngPath),
        publishedPng: fs.readFileSync(path.join(ctxOptions.outputDir, `${fixture.slug}.png`)),
        capture: closeCaptureObservation(sourceSvgBytes, loadedSvg, before, after),
        rawSvgSha256: sha256(sourceSvgBytes),
        canonicalSourceSha256: sha256(Buffer.from(fixture.canonicalSource)),
      });
    }
    published = true;
  } catch (error) {
    const detail = error instanceof Error ? error.message : "unclassified rasterization failure";
    throw new Error(`Rasterization failed; attempt retained at ${attemptDir}: ${detail}`);
  } finally {
    if (published) fs.rmSync(attemptDir, { recursive: true, force: true });
  }
}

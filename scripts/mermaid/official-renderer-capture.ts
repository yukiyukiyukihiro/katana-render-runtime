import fs from "node:fs";
import path from "node:path";
import type { DiagramTheme } from "./diagram_theme";
import {
  type JsonValue,
  parseJsonValue,
  publishMermaidPair,
  sha256,
} from "./mermaid-pair-manifest";
import { captureConfig, resizeCapture, waitForSvgImages } from "./official-renderer-capture-config";
import {
  type RendererOptions,
  type RenderFixture,
  requireRasterSession,
} from "./official-renderer-options";
import type { FontReadyDocument, PageHandle } from "./official-renderer-types";
import {
  closeCaptureObservation,
  type LoadedSvgObservation,
  observeCaptureSnapshot,
} from "./raster-capture-observation";
export async function capture(
  ctxOptions: RendererOptions,
  ctxTheme: DiagramTheme,
  page: PageHandle,
  fixture: RenderFixture,
  svg: string,
  preserveSvgBytes: boolean,
  provenancePath: string,
  strict: boolean,
  loadedSvg: LoadedSvgObservation | null,
) {
  const attemptDir = fs.mkdtempSync(path.join(ctxOptions.outputDir, `.capture-${fixture.slug}-`));
  const pngPath = path.join(attemptDir, `${fixture.slug}.png`);
  let published = false;
  try {
    await resizeCapture(page, strict);
    if (strict) await waitForSvgImages(page);
    await page.evaluate(() => (document as FontReadyDocument).fonts.ready);
    const before = strict ? await observeCaptureSnapshot(page) : null;
    const screenshot = await page.locator("#capture").screenshot({
      path: pngPath,
      omitBackground: false,
    });
    const after = strict ? await observeCaptureSnapshot(page) : null;
    const sourceSvg = Buffer.from(preserveSvgBytes ? svg : svg.replace(/[ \t]+$/gm, ""), "utf8");
    const renderedSvg = Buffer.from(svg, "utf8");
    const provenanceDocument = parseJsonValue(
      fs.readFileSync(provenancePath, "utf8"),
      "official renderer provenance",
    );
    const manifest = publishMermaidPair({
      directory: ctxOptions.outputDir,
      attemptDirectory: attemptDir,
      slug: fixture.slug,
      role: "official",
      sourceSvg,
      renderedSvg,
      png: screenshot,
      provenance: {
        path: "embedded:official-renderer-provenance",
        sha256: sha256(Buffer.from(JSON.stringify(provenanceDocument))),
        document: provenanceDocument,
      },
      config: captureConfig(
        ctxTheme,
        ctxOptions,
        fixture,
        preserveSvgBytes,
        strict,
        before?.viewport,
      ),
      runtimeAssets: officialRuntimeAssets(provenanceDocument),
    });
    if (strict) {
      if (before === null || after === null || loadedSvg === null)
        throw new Error("Actual official capture observation missing");
      requireRasterSession(ctxOptions).recordPublishedPair({
        manifest,
        sourceSvg,
        renderedSvg,
        screenshot,
        attemptPng: fs.readFileSync(pngPath),
        publishedPng: fs.readFileSync(path.join(ctxOptions.outputDir, `${fixture.slug}.png`)),
        capture: closeCaptureObservation(sourceSvg, loadedSvg, before, after),
        rawSvgSha256: sha256(sourceSvg),
        canonicalSourceSha256: sha256(Buffer.from(fixture.canonicalSource ?? "")),
      });
    }
    published = true;
  } catch (error) {
    const detail = error instanceof Error ? error.message : "unclassified capture failure";
    throw new Error(`Official capture failed; attempt retained at ${attemptDir}: ${detail}`);
  } finally {
    if (published) fs.rmSync(attemptDir, { recursive: true, force: true });
  }
}
export async function setPrimarySvg(page: PageHandle, svg: string) {
  return page.evaluate(
    ({ value }) => {
      const diagramElement = document.getElementById("diagram") as HTMLElement;
      diagramElement.innerHTML = value;
    },
    { value: svg },
  );
}
function officialRuntimeAssets(document: JsonValue): Array<{ path: string; sha256: string }> {
  const root = jsonObject(document, "official renderer provenance");
  const rendererAssets = root.rendererAssets;
  if (rendererAssets === undefined)
    throw new Error("Official provenance is missing rendererAssets");
  const assets = jsonObject(rendererAssets, "official renderer asset bindings");
  const mermaidAsset = assets.mermaid;
  const zenumlAsset = assets.zenuml;
  if (mermaidAsset === undefined || zenumlAsset === undefined) {
    throw new Error("Official provenance is missing renderer runtime asset bindings");
  }
  const records: JsonValue[] = [mermaidAsset, zenumlAsset];
  for (const key of ["runtimeScripts", "configSourceFiles"] as const) {
    const collection = assets[key];
    if (!Array.isArray(collection)) throw new Error(`Official provenance is missing ${key}`);
    records.push(...collection);
  }
  return records.map((record) => {
    const binding = jsonObject(record, "official renderer asset binding");
    if (typeof binding.path !== "string" || typeof binding.sha256 !== "string") {
      throw new Error("Official renderer asset binding is incomplete");
    }
    return { path: binding.path, sha256: binding.sha256 };
  });
}
function jsonObject(value: JsonValue | undefined, label: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`${label} is not an object`);
  }
  return value;
}

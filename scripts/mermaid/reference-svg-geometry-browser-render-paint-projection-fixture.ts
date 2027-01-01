import fs from "node:fs";
import { DiagramTheme } from "./diagram_theme";
import { fileSha256 } from "./mermaid-pair-manifest";
import type { PaintProjectedReferenceInput } from "./neutral-svg-browser-rasterizer";
import type { FontReadyDocument, PageHandle } from "./official-renderer-types";
import { assignStrictSvg, resizeSvgCapture } from "./raster-capture-observation";
import { rasterCaptureHtml } from "./rasterize-svg-dir";
import {
  type PaintProjectionFixture,
  paintProjectionPaths,
} from "./reference-svg-geometry-browser-native-shape-bridge-fixture";
import {
  paintProjectionSvg,
  projectionFixture,
} from "./reference-svg-geometry-browser-projection-fixture";
import { waitForStrictSvgExternalImages } from "./strict-svg-external-images";
export async function createPaintProjectionFixture(
  root: string,
  page: PageHandle,
): Promise<PaintProjectionFixture> {
  const officialSvg = paintProjectionSvg("#444444", "#222222"),
    candidateSvg = paintProjectionSvg("#4682d8", "#e8edf4"),
    paths = paintProjectionPaths(root),
    screenshots = await renderPaintProjectionFixture(
      officialSvg,
      candidateSvg,
      paths.officialPngPath,
      paths.candidatePngPath,
      paths.missingLabelPngPath,
      paths.missingEdgePngPath,
      page,
    );
  fs.writeFileSync(paths.officialSvgPath, officialSvg, { flag: "wx" });
  fs.writeFileSync(paths.candidateSvgPath, candidateSvg, { flag: "wx" });
  return projectionFixture(paths, officialSvg, candidateSvg, screenshots);
}
async function renderPaintProjectionFixture(
  officialSvg: string,
  candidateSvg: string,
  officialPngPath: string,
  candidatePngPath: string,
  missingLabelPngPath: string,
  missingEdgePngPath: string,
  page: PageHandle,
) {
  const variants = [
    { svg: officialSvg, outputPath: officialPngPath, removeElement: null },
    { svg: candidateSvg, outputPath: candidatePngPath, removeElement: null },
    { svg: candidateSvg, outputPath: missingLabelPngPath, removeElement: "text" },
    { svg: candidateSvg, outputPath: missingEdgePngPath, removeElement: "line" },
  ] as const;
  for (const variant of variants) {
    await renderProjectionPng(page, variant.svg, variant.outputPath, variant.removeElement);
  }
  return {
    officialPngSha256: fileSha256(officialPngPath),
    candidatePngSha256: fileSha256(candidatePngPath),
  };
}
export async function renderProjectionPng(
  page: PageHandle,
  svg: string,
  outputPath: string,
  removeElement: "text" | "line" | null,
) {
  await page.setContent(rasterCaptureHtml(DiagramTheme.parse("dark")), { waitUntil: "load" });
  await assignStrictSvg(page, svg);
  await resizeSvgCapture(page, true, "strictViewBox");
  await waitForStrictSvgExternalImages(page);
  await page.evaluate(() => (document as FontReadyDocument).fonts.ready);
  if (removeElement !== null) {
    await page.evaluate((selector: "text" | "line") => {
      const element = document.querySelector(`#diagram svg ${selector}`);
      if (element === null) throw new Error(`Fixture SVG ${selector} is missing`);
      element.remove();
    }, removeElement);
  }
  await page.locator("#capture").screenshot({ path: outputPath, omitBackground: false });
}
export interface FontIsolationInput extends PaintProjectedReferenceInput {
  outputDirectory: string;
}

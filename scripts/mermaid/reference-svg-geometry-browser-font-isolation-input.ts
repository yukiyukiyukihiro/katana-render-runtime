import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { Browser } from "playwright";
import { expect } from "playwright/test";
import { DiagramTheme } from "./diagram_theme";
import { fileSha256 } from "./mermaid-pair-manifest";
import type { scoreNativeFramePaintProjection } from "./native-frame-evidence";
import type { rasterizePaintProjectedReferenceBatch } from "./neutral-svg-browser-rasterizer";
import type { FontReadyDocument, PageHandle } from "./official-renderer-types";
import {
  assignStrictSvg,
  prepareStrictSvgCapture,
  resizeSvgCapture,
} from "./raster-capture-observation";
import { rasterCaptureHtml } from "./rasterize-svg-dir";
import type { PaintProjectionObservation } from "./reference-svg-geometry-browser-native-shape-bridge-fixture";
import { paintProjectionSvg } from "./reference-svg-geometry-browser-projection-fixture";
import {
  type FontIsolationInput,
  renderProjectionPng,
} from "./reference-svg-geometry-browser-render-paint-projection-fixture";
import { waitForStrictSvgExternalImages } from "./strict-svg-external-images";
import { captureMarkerFixture } from "./svg-marker-browser-capture";
export async function createFontIsolationInput(
  root: string,
  candidatePage: PageHandle,
  browser: import("playwright").Browser,
): Promise<FontIsolationInput> {
  const slug = "paint-font-isolation",
    officialSvg = paintProjectionSvg("#444444", "#222222").replace(
      "DELETE LABEL TEXT",
      "OFFICIAL FONT TEXT",
    ),
    candidateSvg = paintProjectionSvg("#444444", "#222222")
      .replace("Arial, sans-serif", "Courier New, monospace")
      .replace("DELETE LABEL TEXT", "CANDIDATE FONT TEXT"),
    officialSvgPath = path.join(root, "official.svg"),
    candidateSvgPath = path.join(root, "candidate.svg"),
    officialPngPath = path.join(root, "official.png"),
    candidatePngPath = path.join(root, "candidate.png"),
    outputDirectory = path.join(root, "projected");
  fs.writeFileSync(officialSvgPath, officialSvg, { flag: "wx" });
  fs.writeFileSync(candidateSvgPath, candidateSvg, { flag: "wx" });
  await renderProjectionPng(candidatePage, candidateSvg, candidatePngPath, null);
  await renderFreshOfficialPng(browser, officialSvg, officialPngPath);
  return {
    slug,
    officialSvgPath,
    officialSvg,
    officialSvgSha256: fileSha256(officialSvgPath),
    officialPngPath,
    officialPngSha256: fileSha256(officialPngPath),
    candidateSvgPath,
    candidateSvg,
    candidateSvgSha256: fileSha256(candidateSvgPath),
    candidatePngPath,
    candidatePngSha256: fileSha256(candidatePngPath),
    outputSvgPath: path.join(outputDirectory, `${slug}-reference.svg`),
    outputPngPath: path.join(outputDirectory, `${slug}-reference.png`),
    outputDirectory,
  };
}
async function renderFreshOfficialPng(
  browser: import("playwright").Browser,
  officialSvg: string,
  outputPath: string,
) {
  const page = await browser.newPage({
    viewport: { width: 1520, height: 845 },
    deviceScaleFactor: 1,
  });
  try {
    await page.setContent(rasterCaptureHtml(DiagramTheme.parse("dark")), { waitUntil: "load" });
    await prepareStrictSvgCapture(page, officialSvg);
    await assignStrictSvg(page, officialSvg);
    await resizeSvgCapture(page, true, "strictViewBox");
    await waitForStrictSvgExternalImages(page);
    await page.evaluate(() => (document as FontReadyDocument).fonts.ready);
    await page.locator("#capture").screenshot({ path: outputPath, omitBackground: false });
  } finally {
    await page.close();
  }
}
export interface ProjectionRun {
  root?: string | undefined;
  observation?: PaintProjectionObservation | undefined;
  fixturePage?: PageHandle | undefined;
  pendingScore?: ReturnType<typeof scoreNativeFramePaintProjection> | undefined;
  pendingProjection?: ReturnType<typeof rasterizePaintProjectedReferenceBatch> | undefined;
}
export async function markerResources(browser: Browser) {
  const root = path.resolve("tests/fixtures/svg-engine/upstream/resvg/tests");
  const page = await browser.newPage({
    viewport: { width: 300, height: 300 },
    deviceScaleFactor: 1,
  });
  try {
    for (const name of ["with-an-image-child", "with-a-text-child"]) {
      const input = `tests/painting/marker/${name}.svg`;
      const inputSha256 = createHash("sha256")
        .update(fs.readFileSync(path.join(root, input)))
        .digest("hex");
      const result = await captureMarkerFixture(page, root, {
        input,
        inputSha256,
        upstreamPngSha256: "0".repeat(64),
      });
      expect(result.png.subarray(0, 8)).toEqual(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
      expect(result.fontLoaded).toBe(true);
      if (name === "with-an-image-child")
        expect(result.resources.some((resource) => resource.path === "resources/image.svg")).toBe(
          true,
        );
    }
  } finally {
    await page.close();
  }
}

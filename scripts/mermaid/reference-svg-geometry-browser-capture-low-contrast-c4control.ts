import fs from "node:fs";
import path from "node:path";
import type { Browser } from "playwright";
import { expect } from "playwright/test";
import { DiagramTheme } from "./diagram_theme";
import type { FontReadyDocument, PageHandle } from "./official-renderer-types";
import { assignStrictSvg, resizeSvgCapture } from "./raster-capture-observation";
import { rasterCaptureHtml } from "./rasterize-svg-dir";
import { MagickOps } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import { scorePaintProjectedReferenceTargets } from "./reference_svg_geometry_scoring";
export type LowContrastC4 = {
  root: string;
  pair: ReferencePair;
  projection: Awaited<ReturnType<typeof scorePaintProjectedReferenceTargets>>;
};
export async function prepareLowContrastC4(root: string, browser: Browser): Promise<LowContrastC4> {
  const page = await browser.newPage({
    viewport: { width: 1520, height: 845 },
    deviceScaleFactor: 1,
  });
  let pair: ReferencePair;
  try {
    pair = await captureLowContrastC4Control(root, page);
  } finally {
    await page.close();
  }
  const output = path.join(root, "projection");
  fs.mkdirSync(output);
  const magick = new MagickOps(path.join(root, "projection-metrics"), null, "dark");
  magick.prepare();
  const projection = await scorePaintProjectedReferenceTargets([pair], output, "dark", magick);
  return { root, pair, projection };
}
async function captureLowContrastC4Control(root: string, page: PageHandle): Promise<ReferencePair> {
  const sourcePath = path.resolve("tests/fixtures/mermaid/en/official-dark/08-04-c4-component.svg");
  const storedSource = fs.readFileSync(sourcePath, "utf8");
  const source = storedSource.replaceAll("#e0e0e0", "#444444");
  const colored = source.replaceAll("#444444", "#e0e0e0");
  expect(colored).not.toBe(source);
  const pair = {
    slug: "08-04-c4-component",
    officialSvgPath: path.join(root, "official.svg"),
    officialPath: path.join(root, "official.png"),
    katanaSvgPath: path.join(root, "candidate.svg"),
    katanaPath: path.join(root, "actual.png"),
  };
  fs.writeFileSync(pair.officialSvgPath, source, { flag: "wx" });
  fs.writeFileSync(pair.katanaSvgPath, colored, { flag: "wx" });
  await renderAaColorControl(page, source, pair.officialPath);
  const originalGeometry = await readColorControlGeometry(page);
  await renderAaColorControl(page, colored, pair.katanaPath);
  expect(await readColorControlGeometry(page)).toEqual(originalGeometry);
  expect(fs.readFileSync(sourcePath, "utf8")).toBe(storedSource);
  return pair;
}
function readColorControlGeometry(page: PageHandle) {
  return page.evaluate(() =>
    Array.from(document.querySelectorAll("#diagram svg text"), (node) => {
      const text = node as SVGTextElement;
      const box = text.getBBox();
      const matrix = text.getScreenCTM();
      if (matrix === null) throw new Error("C4 control text has no screen transform");
      const style = getComputedStyle(text);
      return {
        text: text.textContent,
        box: [box.x, box.y, box.width, box.height],
        matrix: [matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f],
        font: [style.fontFamily, style.fontSize, style.fontWeight, style.fontStyle],
      };
    }),
  );
}
export async function renderAaColorControl(page: PageHandle, svg: string, output: string) {
  await page.setContent(rasterCaptureHtml(DiagramTheme.parse("dark")), { waitUntil: "load" });
  await assignStrictSvg(page, svg);
  await resizeSvgCapture(page, true, "strictViewBox");
  await page.evaluate(() => (document as FontReadyDocument).fonts.ready);
  await page.locator("#capture").screenshot({ path: output, omitBackground: false });
}
export const naturalViewBoxSizingCases = [
  {
    relativePath: "tests/fixtures/mermaid/en/official-dark/08-01-c4-context-simple.svg",
    viewBox: [0, -70, 1148, 441],
  },
  {
    relativePath: "tests/fixtures/mermaid/en/official-dark/22-01-tree-view-simple.svg",
    viewBox: [-0.5, 0, 124.828125, 232],
  },
] as const;

import fs from "node:fs";
import path from "node:path";
import { expect } from "playwright/test";
import { DiagramTheme } from "./diagram_theme";
import type { FontReadyDocument, PageHandle } from "./official-renderer-types";
import { assignStrictSvg, resizeSvgCapture } from "./raster-capture-observation";
import { rasterCaptureHtml } from "./rasterize-svg-dir";
import { MagickOps } from "./reference_image_ops";
import {
  type naturalViewBoxSizingCases,
  renderAaColorControl,
} from "./reference-svg-geometry-browser-capture-low-contrast-c4control";
export async function runAaColorControl(root: string, page: PageHandle) {
  const images = await captureAaColorControl(root, page),
    comparisonRoot = path.join(root, "comparison"),
    magick = new MagickOps(comparisonRoot, null, "dark");
  magick.prepare();
  const colorOnly = magick.compareRgbChannelEdgeSupportImages(
      images.official,
      images.recolored,
      comparisonRoot,
      "chrome-aa-color-only",
    ),
    geometryShift = magick.compareRgbChannelEdgeSupportImages(
      images.official,
      images.shifted,
      comparisonRoot,
      "chrome-aa-geometry-shift",
    );
  expect(colorOnly.score).toBeGreaterThanOrEqual(99);
  expect(
    magick.comparePaintProjectedImages(
      images.official,
      images.recolored,
      comparisonRoot,
      "chrome-aa-color-rgb",
    ).score,
  ).toBeLessThan(99);
  expect(geometryShift.score).toBeLessThan(99);
}
async function captureAaColorControl(root: string, page: PageHandle) {
  const images = {
    official: path.join(root, "official.png"),
    recolored: path.join(root, "recolored.png"),
    shifted: path.join(root, "shifted.png"),
  };
  await renderAaColorControl(page, aaColorControlSvg("#29415f", "#f2f4f8", 0), images.official);
  await renderAaColorControl(page, aaColorControlSvg("#8d3b5a", "#ffe29a", 0), images.recolored);
  await renderAaColorControl(page, aaColorControlSvg("#8d3b5a", "#ffe29a", 1), images.shifted);
  return images;
}
function aaColorControlSvg(panel: string, text: string, shift: number): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="160" height="80" viewBox="0 0 160 80"><defs><filter id="shadow" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="2" dy="2" stdDeviation="1.5" flood-color="${text}" flood-opacity="0.45"/></filter></defs><rect width="160" height="80" fill="#111827"/><g transform="translate(${shift},0)" filter="url(#shadow)"><rect x="12" y="12" width="112" height="42" rx="6" fill="${panel}" stroke="${text}" stroke-width="2"/><line x1="18" y1="62" x2="118" y2="62" stroke="${text}" stroke-width="3"/><text x="20" y="38" fill="${text}" font-family="Arial, sans-serif" font-size="16">日本語 AA</text></g></svg>`;
}
export async function expectNaturalViewBoxSizing(
  page: PageHandle,
  fixture: (typeof naturalViewBoxSizingCases)[number],
  mode: "strictViewBox" | "officialFallback",
) {
  const svg = fs.readFileSync(path.join(process.cwd(), fixture.relativePath), "utf8");
  await page.setContent(rasterCaptureHtml(DiagramTheme.parse("dark")), { waitUntil: "load" });
  const loaded = await assignStrictSvg(page, svg),
    before = await page.evaluate(() => {
      const element = document.querySelector("#diagram svg") as SVGSVGElement;
      return {
        outerHTML: element.outerHTML,
        width: element.getAttribute("width"),
        height: element.getAttribute("height"),
        viewBox: element.getAttribute("viewBox"),
      };
    });
  expect(loaded.assignedSvgSerialization).toBe(before.outerHTML);
  expect(before.width).toBe("100%");
  expect(before.height).toBeNull();
  expect(before.viewBox?.trim().split(/[ ,]+/).map(Number)).toEqual(Array.from(fixture.viewBox));

  await resizeSvgCapture(page, true, mode);
  await page.evaluate(() => (document as FontReadyDocument).fonts.ready);
  const geometry = await page.evaluate(() => {
    const capture = document.getElementById("capture") as HTMLElement,
      diagram = document.getElementById("diagram") as HTMLElement,
      svgElement = document.querySelector("#diagram svg") as SVGSVGElement,
      captureBox = capture.getBoundingClientRect(),
      diagramBox = diagram.getBoundingClientRect(),
      svgBox = svgElement.getBoundingClientRect();
    return {
      capture: { width: captureBox.width, height: captureBox.height },
      diagram: {
        x: diagramBox.x,
        y: diagramBox.y,
        width: diagramBox.width,
        height: diagramBox.height,
      },
      svg: { width: svgBox.width, height: svgBox.height },
      rootFontSize: getComputedStyle(svgElement).fontSize,
      width: svgElement.getAttribute("width"),
      height: svgElement.getAttribute("height"),
      viewBox: (svgElement.getAttribute("viewBox") ?? "").trim().split(/[ ,]+/).map(Number),
      outerHTML: svgElement.outerHTML,
    };
  });
  expect(geometry.capture).toEqual({
    width: Math.ceil(fixture.viewBox[2]) + 24,
    height: Math.ceil(fixture.viewBox[3]) + 24,
  });
  expect(geometry.diagram.width).toBe(fixture.viewBox[2]);
  expect(geometry.diagram.height).toBe(fixture.viewBox[3]);
  expect(geometry.svg).toEqual({ width: fixture.viewBox[2], height: fixture.viewBox[3] });
  expect(geometry.rootFontSize).toBe("16px");
  expect(geometry.width).toBe(before.width);
  expect(geometry.height).toBe(before.height);
  expect(geometry.viewBox).toEqual(Array.from(fixture.viewBox));
  expect(geometry.outerHTML).toBe(before.outerHTML);
}

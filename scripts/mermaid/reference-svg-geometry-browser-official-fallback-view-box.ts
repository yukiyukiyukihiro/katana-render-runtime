import { expect } from "playwright/test";
import { DiagramTheme } from "./diagram_theme";
import type { PageHandle } from "./official-renderer-types";
import { assignStrictSvg, resizeSvgCapture } from "./raster-capture-observation";
import { rasterCaptureHtml } from "./rasterize-svg-dir";
export async function expectOfficialFallbackWithoutViewBox(page: PageHandle) {
  const svg =
    '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="80"><rect width="160" height="80"/></svg>';
  await page.setContent(rasterCaptureHtml(DiagramTheme.parse("dark")), { waitUntil: "load" });
  const loaded = await assignStrictSvg(page, svg);
  await resizeSvgCapture(page, true, "officialFallback");
  const result = await page.evaluate(() => {
    const element = document.querySelector("#diagram svg") as SVGSVGElement,
      diagram = document.getElementById("diagram") as HTMLElement;
    return {
      outerHTML: element.outerHTML,
      width: element.getAttribute("width"),
      height: element.getAttribute("height"),
      diagramStyleWidth: diagram.style.width,
      diagramStyleHeight: diagram.style.height,
    };
  });
  expect(loaded.assignedSvgSerialization).toBe(result.outerHTML);
  expect(result.width).toBe("160");
  expect(result.height).toBe("80");
  expect(result.diagramStyleWidth).toBe("");
  expect(result.diagramStyleHeight).toBe("");
}

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { Browser } from "playwright";
import { expect } from "playwright/test";
import { rasterizePaintProjectedReferenceBatch } from "./neutral-svg-browser-rasterizer";
import { createFontIsolationInput } from "./reference-svg-geometry-browser-font-isolation-input";
export async function candidateFonts(browser: Browser) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "krr-paint-font-isolation-")),
    candidatePage = await browser.newPage({
      viewport: { width: 1520, height: 845 },
      deviceScaleFactor: 1,
    });
  try {
    const input = await createFontIsolationInput(root, candidatePage, browser),
      projected = await rasterizePaintProjectedReferenceBatch(
        [input],
        input.outputDirectory,
        "dark",
      ),
      record = projected.records[0];
    if (record === undefined) throw new Error("Font isolation raster was not produced");
    const projectedSvg = fs.readFileSync(record.projectedReferenceSvgPath, "utf8");
    expect(input.candidateSvg).toContain('font-family="Courier New, monospace"');
    expect(projectedSvg).toContain('font-family="Arial, sans-serif"');
    expect(projectedSvg).not.toContain("Courier New, monospace");
    expect(record.officialCaptureViewport).toEqual({
      width: record.width,
      height: record.height,
      deviceScaleFactor: 1,
    });
    expect(record.candidateCaptureViewport.deviceScaleFactor).toBe(1);
    expect(record.officialPaintVisibilitySha256).toBe(record.paintVisibilitySha256);
    expect(record.projectedReferencePngSha256).toBe(input.officialPngSha256);
    expect(fs.readFileSync(record.projectedReferencePngPath)).toEqual(
      fs.readFileSync(input.officialPngPath),
    );
  } finally {
    await candidatePage.close();
    fs.rmSync(root, { recursive: true, force: true });
  }
}

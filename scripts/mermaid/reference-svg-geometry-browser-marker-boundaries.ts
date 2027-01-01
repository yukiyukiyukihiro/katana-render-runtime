import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { Browser } from "playwright";
import type { TestInfo } from "playwright/test";
import { expect } from "playwright/test";
import {
  type markerBoundaryCases,
  markerPixelSamples,
} from "./reference-svg-geometry-browser-marker-pixel-samples";
export async function markerBoundaries(
  browser: Browser,
  testInfo: TestInfo,
  fixture: (typeof markerBoundaryCases)[number],
) {
  const sourcePath = path.resolve(
    "tests/fixtures/svg-engine/upstream/resvg/tests/tests/painting",
    fixture.path,
  );
  const bytes = fs.readFileSync(sourcePath);
  const sourceSha256 = createHash("sha256").update(bytes).digest("hex");
  const page = await browser.newPage({
    viewport: { width: 300, height: 300 },
    deviceScaleFactor: 1,
  });
  try {
    const samples = await markerPixelSamples(page, bytes, fixture.points);
    const controlBytes = "control" in fixture ? fs.readFileSync(fixture.control) : undefined;
    const control = controlBytes && {
      sourceSha256: createHash("sha256").update(controlBytes).digest("hex"),
      samples: await markerPixelSamples(page, controlBytes, fixture.points),
    };
    await testInfo.attach("marker-boundary-observation", {
      body: Buffer.from(
        JSON.stringify(
          {
            sourcePath,
            sourceSha256,
            chromeVersion: browser.version(),
            width: 300,
            height: 300,
            samples,
            control,
          },
          null,
          2,
        ),
      ),
      contentType: "application/json",
    });
    if ("expected" in fixture) {
      for (const sample of samples) {
        expect(sample.premultiplied, `${fixture.path} (${sample.x}, ${sample.y})`).toEqual(
          fixture.expected,
        );
      }
    } else {
      if (!control) throw new Error("Missing direct-triangle control");
      expect(samples.map(({ premultiplied }) => premultiplied)).toEqual(
        control.samples.map(({ premultiplied }) => premultiplied),
      );
      expect(samples.find(({ x, y }) => x === 143 && y === 35)?.premultiplied).toEqual([
        0, 0, 191, 191,
      ]);
      expect(samples.find(({ x, y }) => x === 143 && y === 38)?.premultiplied).toEqual([
        0, 0, 0, 0,
      ]);
    }
  } finally {
    await page.close();
  }
}

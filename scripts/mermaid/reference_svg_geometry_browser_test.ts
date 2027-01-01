import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test as base, expect } from "playwright/test";
import { rasterizePaintProjectedReferenceBatch } from "./neutral-svg-browser-rasterizer";
import { candidateFonts } from "./reference-svg-geometry-browser-candidate-fonts";
import {
  type LowContrastC4,
  prepareLowContrastC4,
} from "./reference-svg-geometry-browser-capture-low-contrast-c4control";
import {
  markerResources,
  type ProjectionRun,
} from "./reference-svg-geometry-browser-font-isolation-input";
import { kerning, rasterMarkup } from "./reference-svg-geometry-browser-kerning";
import { expectLowContrastC4ProductScore } from "./reference-svg-geometry-browser-low-contrast-c4product-score";
import { markerBoundaries } from "./reference-svg-geometry-browser-marker-boundaries";
import { markerBoundaryCases } from "./reference-svg-geometry-browser-marker-pixel-samples";
import type { PaintProjectionScoreCase } from "./reference-svg-geometry-browser-native-shape-bridge-fixture";
import {
  browserGeometry,
  officialViewBox,
} from "./reference-svg-geometry-browser-official-view-box";
import {
  browserIdentity,
  closeProjection,
  edgeSupport,
  prepareProjection,
} from "./reference-svg-geometry-browser-prepare-projection";
import {
  drainProjection,
  failedProjection,
  neutralRaster,
  orderedProjection,
  projectedScore,
  shapeBridge,
} from "./reference-svg-geometry-browser-projected-score";
import {
  createPaintProjectionInput,
  paintProjectionSvgWithIds,
} from "./reference-svg-geometry-browser-projection-fixture";
import {
  invalidViewBox,
  unboundXlink,
  viewportCapture,
} from "./reference-svg-geometry-browser-viewport-capture";

const test = base.extend<{ lowContrastC4: LowContrastC4 }>({
  lowContrastC4: [
    async ({ browser }, use) => {
      const root = fs.realpathSync(
        fs.mkdtempSync(path.join(os.tmpdir(), "krr-c4-low-contrast-control-")),
      );
      try {
        await use(await prepareLowContrastC4(root, browser));
      } finally {
        fs.rmSync(root, { recursive: true, force: true });
      }
    },
    // 実画像の取得とImageMagickの採点が終わるまで、一時ディレクトリを保持する。
    { timeout: 10_000 },
  ],
});
test("marker DOM capture loads original image and font resources", ({ browser }) =>
  markerResources(browser));
for (const fixture of markerBoundaryCases) {
  test(`Chrome observes original SVG marker boundary: ${fixture.path}`, ({ browser }, testInfo) =>
    markerBoundaries(browser, testInfo, fixture));
}
test("SVG tspan boundaries preserve within-span kerning with a bundled font", ({ browser }) =>
  kerning(browser));
test.describe("low-contrast C4 color changes pass the paint-aligned actual PNG gate", () => {
  test("keeps RGB below 99 while actual PNG shape passes", ({ lowContrastC4 }) => {
    const { root, pair, projection } = lowContrastC4;
    expectLowContrastC4ProductScore(root, pair, projection);
  });
});
test("strict raster sizing preserves SVG markup and resolves percentage width from the viewBox", () =>
  rasterMarkup());
test("SVG circle and ellipse bounds use browser float32 geometry", ({ browser }) =>
  browserGeometry(browser));
test("official strict sizing keeps comma-separated raw viewBox dimensions after assignment", ({
  browser,
}) => officialViewBox(browser));
test("strict capture prepares raw dimensions before layout across initial viewports", ({
  browser,
}) => viewportCapture(browser));
test("strict capture rejects invalid viewBox before changing the capture", ({ browser }) =>
  invalidViewBox(browser));
test("Chrome innerHTML parses unbound xlink before strict SVG capture sizing", ({ browser }) =>
  unboundXlink(browser));
test("Chrome AA color-only changes preserve edge support while geometry shifts do not", ({
  browser,
}) => edgeSupport(browser));
const paintProjectionScoreCases: readonly PaintProjectionScoreCase[] = [
  {
    title: "keeps the color-only candidate exact while changing RGB and preserving SVG bytes",
    label: "color-only",
    pngPath: (fixture) => fixture.input.candidatePngPath,
    passes: true,
  },
  {
    title: "rejects a candidate with a missing label",
    label: "missing-label",
    pngPath: (fixture) => fixture.missingLabelPngPath,
    passes: false,
  },
  {
    title: "rejects a candidate with a missing edge",
    label: "missing-edge",
    pngPath: (fixture) => fixture.missingEdgePngPath,
    passes: false,
  },
];
test.describe("paint projection evaluates actual candidate pixels", () => {
  const run: ProjectionRun = {};

  test.beforeAll(({ browser }) => prepareProjection(run, browser));

  test("raster batches use the launched Chromium executable", () => browserIdentity(run));

  test.afterAll(() => closeProjection(run));

  for (const item of paintProjectionScoreCases) {
    test(item.title, () => projectedScore(run, item));
  }

  test("keeps the neutral geometry raster exact", () => neutralRaster(run));

  test("parallel paint projection preserves input order and singleton PNG bytes", () =>
    orderedProjection(run));

  test("parallel paint projection drains the successful input before rejecting", () =>
    drainProjection(run));

  test("parallel paint projection preserves both input failures", () => failedProjection(run));
  test("component scorer forwards frame PNG and preserves paint shape controls", () =>
    shapeBridge(run));
});
const paintProjectionIdMapCases = [
  {
    name: "same mapping",
    candidateIds: ["candidate-root", "shared", "shared"] as const,
    officialIds: ["official-root", "target-shared", "target-shared"] as const,
    rejected: false,
  },
  {
    name: "source maps to different targets",
    candidateIds: ["candidate-root", "shared", "shared"] as const,
    officialIds: ["official-root", "target-a", "target-b"] as const,
    rejected: true,
  },
  {
    name: "targets map from different sources",
    candidateIds: ["candidate-root", "source-a", "source-b"] as const,
    officialIds: ["official-root", "target-shared", "target-shared"] as const,
    rejected: true,
  },
];
for (const item of paintProjectionIdMapCases) {
  test(`paint projection allows repeated IDs only for one-to-one repeated mappings: ${item.name}`, () =>
    repeatedMappings(item));
}
test("paint projection isolates candidate font context from official rasterization", ({
  browser,
}) => candidateFonts(browser));
async function repeatedMappings(item: (typeof paintProjectionIdMapCases)[number]) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "krr-paint-id-map-"));
  try {
    const input = createPaintProjectionInput(
      root,
      paintProjectionSvgWithIds(item.officialIds, "#444444"),
      paintProjectionSvgWithIds(item.candidateIds, "#4682d8"),
    );
    const run = rasterizePaintProjectedReferenceBatch(
      [input],
      path.join(root, "projected"),
      "dark",
    );
    if (item.rejected) {
      await expect(run).rejects.toThrow("Paint projection cannot map an SVG reference ID");
    } else {
      await expect(run).resolves.toMatchObject({ records: [{ slug: input.slug }] });
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

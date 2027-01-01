import { expect, test } from "bun:test";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import { scoreNativeProductRows } from "./native-product-score";
import {
  drawDiagram,
  HEIGHT,
  WIDTH,
  withFixture,
} from "./native-product-score-fixture-draw-diagram";
import { scoreFixture } from "./native-product-score-fixture-re-fixture-fixture-fixture-actual";
import { MagickOps } from "./reference_image_ops";
export function registerRgbReads(): void {
  test("native product RGB score reads actual frame PNG and rejects missing frames", () =>
    withFixture((fixture) => {
      const browserPath = path.join(fixture.root, "browser.png"),
        nativePath = path.join(fixture.root, "native.png");
      drawDiagram(browserPath);
      drawDiagram(nativePath, { shiftX: 3 });
      const browserScore = new MagickOps(path.join(fixture.root, "browser-magick"), null, "dark");
      browserScore.prepare();
      expect(
        browserScore.comparePaintProjectedImages(
          fixture.officialPath,
          browserPath,
          path.join(fixture.root, "browser-magick", "work"),
          fixture.pair.slug,
        ).score,
      ).toBe(100);
      expect(scoreFixture(fixture, nativePath, "rgb-mismatch")?.passed).toBe(false);
      expect(scoreFixture(fixture, fixture.officialPath, "rgb-match")?.passed).toBe(true);
      expect(() =>
        scoreNativeProductRows(
          [fixture.pair],
          [],
          new Map(),
          new Map(),
          new MagickOps(path.join(fixture.root, "missing"), null, "dark"),
          path.join(fixture.root, "missing"),
        ),
      ).toThrow("Native product frame inventory differs");
    }, "native-product-score-fixture"));
  test("native product scoring records known dimension failures and continues the batch", () =>
    withFixture((fixture) => {
      const wrongSize = path.join(fixture.root, "wrong-size-native.png");
      drawDiagram(wrongSize, { width: WIDTH - 1 });
      const batch = scoreNativeProductRows(
        [fixture.pair],
        [{ slug: fixture.pair.slug, png: { path: wrongSize, sha256: fileSha256(wrongSize) } }],
        new Map(),
        new Map(),
        new MagickOps(path.join(fixture.root, "known-dimension-failure"), null, "dark"),
        path.join(fixture.root, "known-dimension-failure"),
      );
      expect(batch.scores).toEqual([]);
      expect(batch.failures).toEqual([
        {
          slug: fixture.pair.slug,
          reason: "paint-projected-raster-dimensions-differ",
          official: { width: WIDTH, height: HEIGHT },
          actual: { width: WIDTH - 1, height: HEIGHT },
        },
      ]);
    }, "native-product-known-dimension-failure"));
  test("native product scoring rethrows non-dimension failures", () =>
    withFixture((fixture) => {
      const frame = {
        slug: fixture.pair.slug,
        png: { path: fixture.officialPath, sha256: "0".repeat(64) },
      };
      expect(() =>
        scoreNativeProductRows(
          [fixture.pair],
          [frame],
          new Map(),
          new Map(),
          new MagickOps(path.join(fixture.root, "unexpected-failure"), null, "dark"),
          path.join(fixture.root, "unexpected-failure"),
        ),
      ).toThrow("Native product PNG digest differs from its evidence");
    }, "native-product-unexpected-failure"));
}

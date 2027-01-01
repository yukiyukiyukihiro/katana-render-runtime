import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import { scoreNativeProductRows } from "./native-product-score";
import { type Fixture, HEIGHT, WIDTH } from "./native-product-score-fixture-draw-diagram";
import { MagickOps } from "./reference_image_ops";
export function scoreFixture(fixture: Fixture, actualPng: string, runName: string) {
  const directory = path.join(fixture.root, runName),
    frame = { slug: fixture.pair.slug, png: { path: actualPng, sha256: fileSha256(actualPng) } },
    projected = {
      policy: "raw-svg-geometry-candidate-computed-paint-v1" as const,
      score: 100,
      structuralIntegrityAccepted: true,
      reasons: [],
      maxTransformDelta: 0,
      fullCanvasRmseScore: 100,
      fullCanvasMaeScore: 100,
      contentRmseScore: 100,
      contentMaeScore: 100,
      width: WIDTH,
      height: HEIGHT,
      evidenceSha256: "a".repeat(64),
    };
  const projectedReference = {
    projectedPng: { path: fixture.projectedPath, sha256: fileSha256(fixture.projectedPath) },
    officialPngSha256: fileSha256(fixture.officialPath),
    actualPngSha256: fileSha256(actualPng),
    evidenceSha256: projected.evidenceSha256,
  };
  return scoreNativeProductRows(
    [fixture.pair],
    [frame],
    new Map([[fixture.pair.slug, projected]]),
    new Map([[fixture.pair.slug, projectedReference]]),
    new MagickOps(directory, null, "dark"),
    directory,
  ).scores[0];
}

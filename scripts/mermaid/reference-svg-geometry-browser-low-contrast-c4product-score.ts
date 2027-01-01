import fs from "node:fs";
import path from "node:path";
import { expect } from "playwright/test";
import { parsePaintProjectedReferenceEvidence } from "./managed-full-compare-results";
import { fileSha256 } from "./mermaid-pair-manifest";
import { scoreNativeProductRows } from "./native-product-score";
import { MagickOps } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import type { scorePaintProjectedReferenceTargets } from "./reference_svg_geometry_scoring";
export function expectLowContrastC4ProductScore(
  root: string,
  pair: ReferencePair,
  projected: Awaited<ReturnType<typeof scorePaintProjectedReferenceTargets>>,
) {
  const evidence = parsePaintProjectedReferenceEvidence(
    JSON.parse(fs.readFileSync(projected.evidencePath, "utf8")),
  );
  const expected = evidence.pairs[0];
  if (expected === undefined) throw new Error("C4 control produced no paint projection");
  const frame = {
    slug: pair.slug,
    png: { path: pair.katanaPath, sha256: fileSha256(pair.katanaPath) },
  };
  const bindings = new Map([
    [
      pair.slug,
      {
        projectedPng: {
          path: expected.projectedReference.pngPath,
          sha256: expected.projectedReference.pngSha256,
        },
        officialPngSha256: fileSha256(pair.officialPath),
        actualPngSha256: frame.png.sha256,
        evidenceSha256: projected.evidenceSha256,
      },
    ],
  ]);
  const directory = path.join(root, "native-score");
  const row = scoreNativeProductRows(
    [pair],
    [frame],
    projected.scores,
    bindings,
    new MagickOps(directory, null, "dark"),
    directory,
  ).scores[0];
  expect(row?.rgbScore).toBeLessThan(99);
  expect(row?.actualPngShape?.score).toBeGreaterThanOrEqual(99);
  expect(row?.passed).toBe(true);
}

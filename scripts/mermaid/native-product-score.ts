import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  assertPaintReference,
  buildNativeProductScoreRow,
  buildPaintAlignedShape,
  indexFrames,
  type NativeProductDimensionFailure,
  type NativeProductFrame,
  type NativeProductPaintReference,
  type NativeProductScoreBatch,
} from "./native-product-score-paint-reference";
import { type MagickOps, PaintProjectedRasterDimensionsError } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import type { PaintProjectedReferenceScore, ReferenceScoreRow } from "./reference_score";
import { ReferenceScorePolicy } from "./reference_score_policy";
import { isNeutralGeometryTargetSlug } from "./reference_svg_geometry";

export type {
  NativeProductDimensionFailure,
  NativeProductFrame,
  NativeProductPaintReference,
  NativeProductScoreBatch,
} from "./native-product-score-paint-reference";
export function scoreNativeProductRows(
  pairs: readonly ReferencePair[],
  frames: readonly NativeProductFrame[],
  projectedScores: ReadonlyMap<string, PaintProjectedReferenceScore>,
  projectedReferences: ReadonlyMap<string, NativeProductPaintReference>,
  magick: MagickOps,
  outputDirectory: string,
): NativeProductScoreBatch {
  const framesBySlug = indexFrames(pairs, frames);
  magick.prepare();
  const policy = new ReferenceScorePolicy(99),
    workDirectory = path.join(outputDirectory, "work");
  const scores: ReferenceScoreRow[] = [],
    failures: NativeProductDimensionFailure[] = [];
  for (const pair of pairs) {
    try {
      scores.push(
        scoreNativeProductRow(
          pair,
          framesBySlug.get(pair.slug),
          projectedScores,
          projectedReferences,
          magick,
          workDirectory,
          policy,
        ),
      );
    } catch (error) {
      if (!(error instanceof PaintProjectedRasterDimensionsError)) {
        throw error;
      }
      failures.push({
        slug: error.slug,
        reason: "paint-projected-raster-dimensions-differ",
        official: error.referenceSize,
        actual: error.actualSize,
      });
    }
  }
  return { scores, failures };
}
function scoreNativeProductRow(
  pair: ReferencePair,
  frame: NativeProductFrame | undefined,
  projectedScores: ReadonlyMap<string, PaintProjectedReferenceScore>,
  projectedReferences: ReadonlyMap<string, NativeProductPaintReference>,
  magick: MagickOps,
  workDirectory: string,
  policy: ReferenceScorePolicy,
): ReferenceScoreRow {
  if (frame === undefined) throw new Error(`Missing native product PNG: ${pair.slug}`);
  const actualPngSha256 = fileSha256(frame.png.path);
  if (actualPngSha256 !== frame.png.sha256) {
    throw new Error(`Native product PNG digest differs from its evidence: ${pair.slug}`);
  }
  const metrics = magick.comparePaintProjectedImages(
      pair.officialPath,
      frame.png.path,
      workDirectory,
      pair.slug,
    ),
    projected = projectedScores.get(pair.slug),
    projectedReference = projectedReferences.get(pair.slug);
  if (isNeutralGeometryTargetSlug(pair.slug) && projected === undefined) {
    throw new Error(`Missing native geometry score: ${pair.slug}`);
  }
  const paintReference = isNeutralGeometryTargetSlug(pair.slug)
    ? assertPaintReference(pair, actualPngSha256, projected, projectedReference)
    : undefined;
  const actualPngShape =
    paintReference === undefined
      ? undefined
      : buildPaintAlignedShape(pair, frame, actualPngSha256, paintReference, magick, workDirectory);
  return buildNativeProductScoreRow(pair.slug, metrics, projected, actualPngShape, policy);
}

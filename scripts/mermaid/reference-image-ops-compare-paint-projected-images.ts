import path from "node:path";
import type { DiagramTheme } from "./diagram_theme";
import {
  cropAt,
  foregroundBounds,
  unionBounds,
} from "./reference-image-ops-compare-drawio-raw-images";
import { scoreMetric } from "./reference-image-ops-metric-result";
import {
  type GeometryImageComparison,
  type ImageSize,
  magick,
  type PaintProjectedImageComparison,
  PaintProjectedRasterDimensionsError,
  type RgbChannelEdgeSupportComparison,
} from "./reference-image-ops-size";
export function compareGeometryImages(
  ctxImageSize: (input: string) => ImageSize,
  ctxCompareNormalizedError: (metric: string, left: string, right: string) => number,
  left: string,
  right: string,
  workDir: string,
  slug: string,
): GeometryImageComparison {
  const leftSize = ctxImageSize(left),
    rightSize = ctxImageSize(right);
  if (leftSize.width !== rightSize.width || leftSize.height !== rightSize.height) {
    throw new Error(`Neutral geometry raster dimensions differ for ${slug}`);
  }
  const bounds = [foregroundBounds(left), foregroundBounds(right)];
  if (bounds.some((bound) => bound.width < 2 || bound.height < 2)) {
    throw new Error(`Neutral geometry raster has no measurable foreground for ${slug}`);
  }
  const roi = unionBounds(bounds, leftSize);
  const officialCrop = path.join(workDir, `${slug}-official-roi.png`),
    candidateCrop = path.join(workDir, `${slug}-candidate-roi.png`);
  cropAt(left, roi, officialCrop);
  cropAt(right, roi, candidateCrop);
  return {
    fullCanvasScore: scoreMetric(ctxCompareNormalizedError, "RMSE", left, right),
    foregroundUnionScore: scoreMetric(
      ctxCompareNormalizedError,
      "RMSE",
      officialCrop,
      candidateCrop,
    ),
    roi,
    width: leftSize.width,
    height: leftSize.height,
  };
}
export function compareRgbChannelEdgeSupportImages(
  ctxImageSize: (input: string) => ImageSize,
  ctxTheme: DiagramTheme,
  ctxCompareNormalizedError: (metric: string, left: string, right: string) => number,
  officialPng: string,
  actualPng: string,
  workDir: string,
  slug: string,
): RgbChannelEdgeSupportComparison {
  const officialSize = ctxImageSize(officialPng),
    actualSize = ctxImageSize(actualPng);
  if (officialSize.width !== actualSize.width || officialSize.height !== actualSize.height) {
    throw new Error(`Actual PNG dimensions differ for ${slug}`);
  }
  const officialEdges = path.join(workDir, `${slug}-official-rgb-edges.png`),
    actualEdges = path.join(workDir, `${slug}-actual-rgb-edges.png`);
  writeRgbChannelEdgeSupport(ctxTheme, officialPng, officialEdges);
  writeRgbChannelEdgeSupport(ctxTheme, actualPng, actualEdges);
  const comparison = compareGeometryImages(
    ctxImageSize,
    ctxCompareNormalizedError,
    officialEdges,
    actualEdges,
    workDir,
    slug,
  );
  return {
    policy: "rgb-channel-edge-support-v1",
    ...comparison,
    score: Math.min(comparison.fullCanvasScore, comparison.foregroundUnionScore),
  };
}
export function comparePaintProjectedImages(
  ctxImageSize: (input: string) => ImageSize,
  ctxCompareNormalizedError: (metric: string, left: string, right: string) => number,
  projectedReference: string,
  candidate: string,
  workDir: string,
  slug: string,
): PaintProjectedImageComparison {
  const referenceSize = ctxImageSize(projectedReference),
    candidateSize = ctxImageSize(candidate);
  if (
    referenceSize.width !== candidateSize.width ||
    referenceSize.height !== candidateSize.height
  ) {
    throw new PaintProjectedRasterDimensionsError(slug, referenceSize, candidateSize);
  }
  const bounds = [foregroundBounds(projectedReference), foregroundBounds(candidate)];
  if (bounds.some((bound) => bound.width < 2 || bound.height < 2)) {
    throw new Error(`Paint projected raster has no measurable foreground for ${slug}`);
  }
  const roi = unionBounds(bounds, referenceSize);
  const referenceCrop = path.join(workDir, `${slug}-projected-reference-roi.png`),
    candidateCrop = path.join(workDir, `${slug}-candidate-source-roi.png`);
  cropAt(projectedReference, roi, referenceCrop);
  cropAt(candidate, roi, candidateCrop);
  const fullCanvasRmseScore = scoreMetric(
      ctxCompareNormalizedError,
      "RMSE",
      projectedReference,
      candidate,
    ),
    fullCanvasMaeScore = scoreMetric(
      ctxCompareNormalizedError,
      "MAE",
      projectedReference,
      candidate,
    ),
    contentRmseScore = scoreMetric(ctxCompareNormalizedError, "RMSE", referenceCrop, candidateCrop),
    contentMaeScore = scoreMetric(ctxCompareNormalizedError, "MAE", referenceCrop, candidateCrop);
  return {
    fullCanvasRmseScore,
    fullCanvasMaeScore,
    contentRmseScore,
    contentMaeScore,
    score: Math.min(fullCanvasRmseScore, fullCanvasMaeScore, contentRmseScore, contentMaeScore),
    roi,
    width: referenceSize.width,
    height: referenceSize.height,
  };
}
function writeRgbChannelEdgeSupport(ctxTheme: DiagramTheme, input: string, output: string) {
  // RGB各chのEdgeを結合し、明度差や色相差を形状scoreへ混ぜず輪郭位置を残す。
  magick([
    input,
    "-background",
    ctxTheme.canvasBackground,
    "-alpha",
    "remove",
    "-alpha",
    "off",
    "-channel",
    "RGB",
    "-separate",
    "+channel",
    "-morphology",
    "Edge",
    "Diamond:1",
    "-evaluate-sequence",
    "max",
    "-threshold",
    "0",
    output,
  ]);
}

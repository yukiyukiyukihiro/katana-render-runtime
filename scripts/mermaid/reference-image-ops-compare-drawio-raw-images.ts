import { execFileSync } from "node:child_process";
import path from "node:path";
import type { DiagramTheme } from "./diagram_theme";
import { padRawImage, scoreMetric } from "./reference-image-ops-metric-result";
import { type GeometryImageComparison, ImageSize, magick } from "./reference-image-ops-size";
export function compareDrawioRawImages(
  ctxImageSize: (input: string) => ImageSize,
  ctxTheme: DiagramTheme,
  ctxCompareNormalizedError: (metric: string, left: string, right: string) => number,
  official: string,
  candidate: string,
  workDir: string,
  slug: string,
): {
  canvasRmseScore: number;
  canvasMaeScore: number;
  contentRmseScore: number;
  contentMaeScore: number;
  dimensionScore: number;
} {
  const officialSize = ctxImageSize(official);
  const candidateSize = ctxImageSize(candidate);
  const width = Math.max(officialSize.width, candidateSize.width);
  const height = Math.max(officialSize.height, candidateSize.height);
  const officialPadded = path.join(workDir, `${slug}-official-raw-padded.png`);
  const candidatePadded = path.join(workDir, `${slug}-candidate-raw-padded.png`);
  padRawImage(ctxTheme, official, width, height, officialPadded);
  padRawImage(ctxTheme, candidate, width, height, candidatePadded);
  const canvasRmseScore = scoreMetric(
    ctxCompareNormalizedError,
    "RMSE",
    officialPadded,
    candidatePadded,
  );
  const canvasMaeScore = scoreMetric(
    ctxCompareNormalizedError,
    "MAE",
    officialPadded,
    candidatePadded,
  );
  const dimensionScore = officialSize.similarityTo(candidateSize) * 100;
  const bounds = [
    foregroundBoundsForDrawio(officialPadded),
    foregroundBoundsForDrawio(candidatePadded),
  ];
  const foreground = bounds.filter((bound) => bound.width > 0 && bound.height > 0);
  if (foreground.length === 0) {
    return {
      canvasRmseScore,
      canvasMaeScore,
      contentRmseScore: 100,
      contentMaeScore: 100,
      dimensionScore,
    };
  }
  const roi = unionBounds(foreground, new ImageSize(width, height));
  const officialCrop = path.join(workDir, `${slug}-official-raw-content.png`);
  const candidateCrop = path.join(workDir, `${slug}-candidate-raw-content.png`);
  cropAt(officialPadded, roi, officialCrop);
  cropAt(candidatePadded, roi, candidateCrop);
  return {
    canvasRmseScore,
    canvasMaeScore,
    contentRmseScore: scoreMetric(ctxCompareNormalizedError, "RMSE", officialCrop, candidateCrop),
    contentMaeScore: scoreMetric(ctxCompareNormalizedError, "MAE", officialCrop, candidateCrop),
    dimensionScore,
  };
}
export function foregroundBounds(input: string): {
  x: number;
  y: number;
  width: number;
  height: number;
} {
  const geometry = execFileSync(
    "magick",
    [input, "-fuzz", "0%", "-trim", "-format", "%wx%h%X%Y", "info:"],
    { encoding: "utf8" },
  );
  return parseTrimGeometry(geometry);
}
function foregroundBoundsForDrawio(input: string): {
  x: number;
  y: number;
  width: number;
  height: number;
} {
  const geometry = execFileSync(
    "magick",
    [input, "-fuzz", "0%", "-trim", "-format", "%wx%h%X%Y", "info:"],
    { encoding: "utf8" },
  ).trim();
  if (/^1x1-1-1$/.test(geometry)) return { x: 0, y: 0, width: 0, height: 0 };
  return parseTrimGeometry(geometry);
}
export function cropAt(input: string, roi: GeometryImageComparison["roi"], output: string) {
  magick([input, "-crop", `${roi.width}x${roi.height}+${roi.x}+${roi.y}`, "+repage", output]);
}
function parseTrimGeometry(value: string): { x: number; y: number; width: number; height: number } {
  const match = value.trim().match(/^(\d+)x(\d+)([+-]\d+)([+-]\d+)$/);
  if (match === null) throw new Error(`ImageMagick foreground bounds are invalid: ${value}`);
  const [, width, height, x, y] = match;
  const result = { width: Number(width), height: Number(height), x: Number(x), y: Number(y) };
  if (Object.values(result).some((part) => !Number.isSafeInteger(part) || part < 0)) {
    throw new Error(`ImageMagick foreground bounds are outside the image: ${value}`);
  }
  return result;
}
export function unionBounds(
  bounds: Array<{ x: number; y: number; width: number; height: number }>,
  image: ImageSize,
): GeometryImageComparison["roi"] {
  const x = Math.min(...bounds.map((bound) => bound.x)),
    y = Math.min(...bounds.map((bound) => bound.y)),
    right = Math.max(...bounds.map((bound) => bound.x + bound.width)),
    bottom = Math.max(...bounds.map((bound) => bound.y + bound.height));
  if (right > image.width || bottom > image.height || right <= x || bottom <= y) {
    throw new Error("Neutral geometry foreground union is invalid");
  }
  return { x, y, width: right - x, height: bottom - y };
}

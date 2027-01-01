import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import path from "node:path";
import type { ReferencePair } from "./reference_pair_repository";
export interface NormalizedPair {
  pair: ReferencePair;
  officialCanvasPath: string;
  katanaCanvasPath: string;
  officialContentPath: string;
  katanaContentPath: string;
  pairImagePath: string;
}
export interface GeometryImageComparison {
  fullCanvasScore: number;
  foregroundUnionScore: number;
  roi: { x: number; y: number; width: number; height: number };
  width: number;
  height: number;
}
export interface RgbChannelEdgeSupportComparison extends GeometryImageComparison {
  policy: "rgb-channel-edge-support-v1";
  score: number;
}
export interface PaintProjectedImageComparison {
  fullCanvasRmseScore: number;
  fullCanvasMaeScore: number;
  contentRmseScore: number;
  contentMaeScore: number;
  score: number;
  roi: { x: number; y: number; width: number; height: number };
  width: number;
  height: number;
}
export class PaintProjectedRasterDimensionsError extends Error {
  readonly referenceSize: ImageSize;
  readonly actualSize: ImageSize;

  constructor(
    readonly slug: string,
    referenceSize: ImageSize,
    actualSize: ImageSize,
  ) {
    super(`Paint projected raster dimensions differ for ${slug}`);
    this.name = "PaintProjectedRasterDimensionsError";
    this.referenceSize = referenceSize;
    this.actualSize = actualSize;
  }
}
export class ImageSize {
  static parse(value: string): ImageSize {
    const [width, height] = value.trim().split(/\s+/).map(Number);
    assert(Number.isFinite(width), `ImageMagick identify parse failed: ${value.trim()}`);
    assert(Number.isFinite(height), `ImageMagick identify parse failed: ${value.trim()}`);
    return new ImageSize(ImageSize.partAt(width), ImageSize.partAt(height));
  }

  private static partAt(value: number | undefined): number {
    if (value === undefined) {
      throw new Error("ImageMagick identify result is incomplete");
    }
    return value;
  }

  constructor(
    public readonly width: number,
    public readonly height: number,
  ) {}

  similarityTo(other: ImageSize): number {
    return Math.min(
      ImageSize.axisSimilarity(this.width, other.width),
      ImageSize.axisSimilarity(this.height, other.height),
    );
  }

  coverageBy(candidate: ImageSize): number {
    return Math.min(
      ImageSize.coverageAxisSimilarity(this.width, candidate.width),
      ImageSize.coverageAxisSimilarity(this.height, candidate.height),
    );
  }

  private static axisSimilarity(left: number, right: number): number {
    return Math.min(left, right) / Math.max(left, right);
  }

  private static coverageAxisSimilarity(expected: number, actual: number): number {
    return Math.min(1, actual / expected);
  }
}
export function normalizedPair(
  ctxWorkDir: string,
  ctxOutputDir: string,
  pair: ReferencePair,
): NormalizedPair {
  return {
    pair,
    officialCanvasPath: path.join(ctxWorkDir, `${pair.slug}-official.png`),
    katanaCanvasPath: path.join(ctxWorkDir, `${pair.slug}-katana.png`),
    officialContentPath: path.join(ctxWorkDir, `${pair.slug}-official-content.png`),
    katanaContentPath: path.join(ctxWorkDir, `${pair.slug}-katana-content.png`),
    pairImagePath: path.join(ctxOutputDir, "pairs", `${pair.slug}.png`),
  };
}
export function magick(args: string[]) {
  execFileSync("magick", args, { stdio: "inherit" });
}

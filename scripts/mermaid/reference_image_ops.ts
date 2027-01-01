import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { DiagramTheme, type DiagramThemeName } from "./diagram_theme";
import type { CropRect } from "./reference_compare_options";
import type { ReferencePair } from "./reference_pair_repository";
import {
  normalizeContent,
  normalizeKatana,
  normalizeOfficial,
  renderContactRow,
} from "./reference-image-ops-canvas-args";
import { compareDrawioRawImages } from "./reference-image-ops-compare-drawio-raw-images";
import {
  compareGeometryImages,
  comparePaintProjectedImages,
  compareRgbChannelEdgeSupportImages,
} from "./reference-image-ops-compare-paint-projected-images";
import { ImageMetricResult } from "./reference-image-ops-metric-result";
import {
  type GeometryImageComparison,
  ImageSize,
  magick,
  type NormalizedPair,
  normalizedPair,
  type PaintProjectedImageComparison,
  type RgbChannelEdgeSupportComparison,
} from "./reference-image-ops-size";

export {
  type GeometryImageComparison,
  ImageSize,
  type NormalizedPair,
  type PaintProjectedImageComparison,
  PaintProjectedRasterDimensionsError,
  type RgbChannelEdgeSupportComparison,
} from "./reference-image-ops-size";
export class MagickOps {
  private workDir: string;
  private theme: DiagramTheme;

  constructor(
    private outputDir: string,
    private crop: CropRect | null,
    themeName: DiagramThemeName,
  ) {
    this.workDir = path.join(outputDir, "work");
    this.theme = DiagramTheme.parse(themeName);
  }

  prepare() {
    fs.rmSync(this.outputDir, { recursive: true, force: true });
    fs.mkdirSync(path.join(this.outputDir, "pairs"), { recursive: true });
    fs.mkdirSync(this.workDir, { recursive: true });
  }

  renderPair(pair: ReferencePair): NormalizedPair {
    const normalized = normalizedPair(this.workDir, this.outputDir, pair);
    normalizeOfficial(this.theme, pair.officialPath, normalized.officialCanvasPath);
    normalizeKatana(this.crop, this.theme, pair.katanaPath, normalized.katanaCanvasPath);
    normalizeContent(this.theme, normalized.officialCanvasPath, normalized.officialContentPath);
    normalizeContent(this.theme, normalized.katanaCanvasPath, normalized.katanaContentPath);
    magick([
      normalized.officialCanvasPath,
      normalized.katanaCanvasPath,
      "+append",
      normalized.pairImagePath,
    ]);
    return normalized;
  }

  renderContactSheet(pairImages: string[]): string {
    const rows: string[] = [];
    for (let index = 0; index < pairImages.length; index += 2) {
      rows.push(renderContactRow(this.workDir, this.theme, pairImages, index, rows.length));
    }
    const output = path.join(this.outputDir, "contact-sheet.png");
    magick([...rows, "-background", this.theme.canvasBackground, "-append", output]);
    return output;
  }

  compareNormalizedError(metric: string, left: string, right: string): number {
    const result = spawnSync("magick", ["compare", "-metric", metric, left, right, "null:"], {
      encoding: "utf8",
    });
    return new ImageMetricResult(result, metric).normalizedError();
  }
  compareDrawioRawImages(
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
    return compareDrawioRawImages(
      this.imageSize.bind(this),
      this.theme,
      this.compareNormalizedError.bind(this),
      official,
      candidate,
      workDir,
      slug,
    );
  }

  imageSize(input: string): ImageSize {
    const result = execFileSync("magick", ["identify", "-format", "%w %h", input], {
      encoding: "utf8",
    });
    return ImageSize.parse(result);
  }
  compareGeometryImages(
    left: string,
    right: string,
    workDir: string,
    slug: string,
  ): GeometryImageComparison {
    return compareGeometryImages(
      this.imageSize.bind(this),
      this.compareNormalizedError.bind(this),
      left,
      right,
      workDir,
      slug,
    );
  }

  compareRgbChannelEdgeSupportImages(
    officialPng: string,
    actualPng: string,
    workDir: string,
    slug: string,
  ): RgbChannelEdgeSupportComparison {
    return compareRgbChannelEdgeSupportImages(
      this.imageSize.bind(this),
      this.theme,
      this.compareNormalizedError.bind(this),
      officialPng,
      actualPng,
      workDir,
      slug,
    );
  }

  comparePaintProjectedImages(
    projectedReference: string,
    candidate: string,
    workDir: string,
    slug: string,
  ): PaintProjectedImageComparison {
    return comparePaintProjectedImages(
      this.imageSize.bind(this),
      this.compareNormalizedError.bind(this),
      projectedReference,
      candidate,
      workDir,
      slug,
    );
  }
}
export function prepareReferenceImageOps(options: {
  outputDir: string;
  katanaCrop: CropRect | null;
  theme: DiagramThemeName;
}): MagickOps {
  const magick = new MagickOps(options.outputDir, options.katanaCrop, options.theme);
  magick.prepare();
  return magick;
}
export function renderAndScoreReferencePairs<Baseline, Score>(
  pairs: ReferencePair[],
  magick: MagickOps,
  loadBaselines: () => Baseline[],
  score: (normalized: NormalizedPair[], baselines: Baseline[]) => Score,
): { normalized: NormalizedPair[]; scores: Score } {
  const normalized = pairs.map((pair) => magick.renderPair(pair));
  return { normalized, scores: score(normalized, loadBaselines()) };
}

import type { SpawnSyncReturns } from "node:child_process";
import type { DiagramTheme } from "./diagram_theme";
import { magick } from "./reference-image-ops-size";

const ImageMetric = {
  parseNormalizedError(value: string): number {
    const match = value.match(/\(([-+]?\d*\.?\d+(?:e[-+]?\d+)?)\)/i);
    if (!match) {
      throw new Error(`ImageMagick metric parse failed: ${value.trim()}`);
    }
    return Number(ImageMetric.matchedValue(match));
  },

  matchedValue(match: RegExpMatchArray): string {
    const value = match.at(1);
    if (value === undefined) {
      throw new Error("ImageMagick metric result is incomplete");
    }
    return value;
  },
};
export class ImageMetricResult {
  constructor(
    private result: SpawnSyncReturns<string>,
    private metric: string,
  ) {}

  normalizedError(): number {
    this.throwIfFailed();
    return ImageMetric.parseNormalizedError(this.metricOutput());
  }

  private throwIfFailed() {
    if (!this.acceptedStatus()) {
      throw new Error(this.failureMessage());
    }
  }

  private acceptedStatus(): boolean {
    return [0, 1].includes(Number(this.result.status));
  }

  private failureMessage(): string {
    return (
      [this.result.stderr.trim(), `ImageMagick compare failed: ${this.metric}`].find(
        (it) => it.length > 0,
      ) ?? `ImageMagick compare failed: ${this.metric}`
    );
  }

  private metricOutput(): string {
    return [this.result.stderr, this.result.stdout].find((it) => it.length > 0) ?? "";
  }
}
export function padRawImage(
  ctxTheme: DiagramTheme,
  input: string,
  width: number,
  height: number,
  output: string,
) {
  magick([
    input,
    "-background",
    ctxTheme.canvasBackground,
    "-gravity",
    "northwest",
    "-extent",
    `${width}x${height}`,
    output,
  ]);
}
export function scoreMetric(
  ctxCompareNormalizedError: (metric: string, left: string, right: string) => number,
  metric: string,
  left: string,
  right: string,
): number {
  return Math.max(0, 100 * (1 - ctxCompareNormalizedError(metric, left, right)));
}

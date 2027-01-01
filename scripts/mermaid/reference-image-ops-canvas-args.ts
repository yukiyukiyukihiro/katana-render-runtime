import path from "node:path";
import type { DiagramTheme } from "./diagram_theme";
import type { CropRect } from "./reference_compare_options";
import { magick } from "./reference-image-ops-size";
export function normalizeOfficial(ctxTheme: DiagramTheme, input: string, output: string) {
  normalizeCanvas(ctxTheme, input, [], output);
}
export function normalizeKatana(
  ctxCrop: CropRect | null,
  ctxTheme: DiagramTheme,
  input: string,
  output: string,
) {
  const cropArgs = ctxCrop === null ? [] : ["-crop", ctxCrop.toMagickArg(), "+repage"];
  normalizeCanvas(ctxTheme, input, cropArgs, output);
}
function normalizeCanvas(ctxTheme: DiagramTheme, input: string, preArgs: string[], output: string) {
  magick([input, ...preArgs, ...canvasArgs(ctxTheme), output]);
}
export function normalizeContent(ctxTheme: DiagramTheme, input: string, output: string) {
  magick([input, "-fuzz", "4%", "-trim", "+repage", ...canvasArgs(ctxTheme), output]);
}
function canvasArgs(ctxTheme: DiagramTheme): string[] {
  return [
    "-resize",
    "760x423",
    "-background",
    ctxTheme.canvasBackground,
    "-gravity",
    "center",
    "-extent",
    "760x423",
  ];
}
export function renderContactRow(
  ctxWorkDir: string,
  ctxTheme: DiagramTheme,
  pairImages: string[],
  index: number,
  rowIndex: number,
): string {
  const row = path.join(ctxWorkDir, `row-${String(rowIndex).padStart(2, "0")}.png`);
  magick([
    firstImage(pairImages, index),
    secondImage(pairImages, index),
    "-background",
    ctxTheme.canvasBackground,
    "+append",
    row,
  ]);
  return row;
}
function secondImage(pairImages: string[], index: number): string {
  return pairImages.at(index + 1) ?? firstImage(pairImages, index);
}
function firstImage(pairImages: string[], index: number): string {
  const image = pairImages.at(index);
  if (image === undefined) {
    throw new Error(`Contact sheet image is missing at index ${index}`);
  }
  return image;
}

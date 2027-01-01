import fs from "node:fs";
import { z } from "zod";
import { DiagramTheme } from "./diagram_theme";
import { rasterCaptureHtml } from "./rasterize-svg-dir";
import {
  PAINT_PROJECTED_REFERENCE_TARGET_SLUGS,
  PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA,
} from "./reference_svg_geometry";
import { svgViewBoxSize } from "./svg-viewbox-size";
export const NATIVE_FRAME_EVIDENCE_SCHEMA = "krr-mermaid-native-frame-evidence-v1" as const;
export const NATIVE_FRAME_TARGETS = PAINT_PROJECTED_REFERENCE_TARGET_SLUGS;
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const filePin = z.object({ path: z.string().min(1), sha256: digest }).strict();
const frame = z
  .object({
    width: z.number().int().positive(),
    height: z.number().int().positive(),
    scale: z.number().positive(),
    scrollY: z.number().finite().nonnegative(),
  })
  .strict();
export const rowSchema = z
  .object({
    slug: z.string().min(1),
    inputSvg: filePin,
    sourcePng: filePin,
    wrapperHtml: filePin,
    png: filePin,
    stdout: filePin,
    stderr: filePin,
    exitEvidence: filePin,
    outputDirectory: z.string().min(1),
    frame,
    argv: z.array(z.string().min(1)).min(1),
    exitCode: z.literal(0),
  })
  .strict();
export const nativeFrameEvidenceSchema = z
  .object({
    schema: z.literal(NATIVE_FRAME_EVIDENCE_SCHEMA),
    language: z.enum(["en", "ja"]),
    probeBinary: filePin,
    runtime: filePin,
    sourceManifest: filePin,
    config: filePin,
    fontContext: filePin,
    rows: z.array(rowSchema),
  })
  .strict();
export type NativeFrameEvidence = z.infer<typeof nativeFrameEvidenceSchema>;
export type NativeFrameScoreInput = Pick<NativeFrameEvidence, "language"> & {
  rows: Array<Pick<NativeFrameEvidence["rows"][number], "slug" | "inputSvg" | "sourcePng" | "png">>;
};
export interface NativeFrameCaptureOptions {
  language: "en" | "ja";
  sourceSvgDirectory: string;
  sourcePngDirectory: string;
  outputDirectory: string;
  probeBinary: { path: string; sha256: string };
  runtime: { path: string; sha256: string };
  sourceManifest: { path: string; sha256: string };
  config: { path: string; sha256: string };
  fontContext: { path: string; sha256: string };
  root: string;
  scale: number;
  scrollY: number;
  slugs?: readonly string[];
}
export function requestedFrameTargets(options: NativeFrameCaptureOptions): readonly string[] {
  const languageTargets =
    options.language === "ja" ? PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA : NATIVE_FRAME_TARGETS;
  return options.slugs ?? languageTargets;
}
export function pngDimensions(filePath: string): {
  width: number;
  height: number;
  scale: number;
  scrollY: number;
} {
  const png = fs.readFileSync(filePath);
  if (png.length < 24 || png[0] !== 0x89 || png.toString("ascii", 1, 4) !== "PNG") {
    throw new Error(`Source PNG is invalid: ${filePath}`);
  }
  return { width: png.readUInt32BE(16), height: png.readUInt32BE(20), scale: 1, scrollY: 0 };
}
export function nativeFrameCaptureWrapper(
  svg: string,
  dimensions: { width: number; height: number },
): string {
  const naturalSize = svgViewBoxSize(svg),
    diagramStyle =
      naturalSize === undefined
        ? ""
        : ` style="width:${naturalSize.width}px;height:${naturalSize.height}px"`;
  return rasterCaptureHtml(DiagramTheme.parse("dark"))
    .replace(
      '<div id="capture">',
      `<div id="capture" style="width:${dimensions.width}px;height:${dimensions.height}px">`,
    )
    .replace('<div id="diagram"></div>', `<div id="diagram"${diagramStyle}>${svg}</div>`);
}
export function pngName(frame: {
  width: number;
  height: number;
  scale: number;
  scrollY: number;
}): string {
  const scale = String(frame.scale).replace(/\.0$/, "");
  return `${frame.width}x${frame.height}-scale-${scale}-scroll-${String(frame.scrollY)}.png`;
}

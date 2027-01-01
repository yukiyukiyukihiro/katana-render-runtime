import fs from "node:fs";
import path from "node:path";
import { captureFontEnvironment } from "../html/catalog-capture-producer-context";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  assertNativeFrameFontContext,
  readNativeFrameCaptureConfig,
} from "./native-frame-capture-context";
import { buildNativeFrameEvidence } from "./native-frame-evidence-capture-row";
import {
  NATIVE_FRAME_TARGETS,
  type NativeFrameCaptureOptions,
  type NativeFrameEvidence,
  type NativeFrameScoreInput,
  requestedFrameTargets,
} from "./native-frame-evidence-capture-wrapper";
import { verifyNativeFrameEvidence } from "./native-frame-evidence-probe";
import type { MagickOps } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import {
  isPaintProjectedReferenceTargetSlug,
  PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA,
} from "./reference_svg_geometry";
import {
  type PaintProjectedReferenceRun,
  scorePaintProjectedReferenceTargets,
} from "./reference_svg_geometry_scoring";

export { parseNativeFrameEvidence } from "./native-frame-evidence-capture-row";
export {
  NATIVE_FRAME_EVIDENCE_SCHEMA,
  NATIVE_FRAME_TARGETS,
  type NativeFrameCaptureOptions,
  type NativeFrameEvidence,
  type NativeFrameScoreInput,
  nativeFrameCaptureWrapper,
  nativeFrameEvidenceSchema,
} from "./native-frame-evidence-capture-wrapper";
export { verifyNativeFrameEvidence } from "./native-frame-evidence-probe";
export function captureNativeFrameEvidence(
  options: NativeFrameCaptureOptions,
): NativeFrameEvidence {
  const normalized = {
    ...options,
    sourceSvgDirectory: path.resolve(options.sourceSvgDirectory),
    sourcePngDirectory: path.resolve(options.sourcePngDirectory),
    outputDirectory: path.resolve(options.outputDirectory),
    root: path.resolve(options.root),
  };
  const config = readNativeFrameCaptureConfig(options.config);
  if (config.scale !== options.scale || config.scrollY !== options.scrollY) {
    throw new Error("Native frame capture arguments differ from the pinned config");
  }
  assertNativeFrameFontContext(options.fontContext, captureFontEnvironment(normalized.root));
  fs.mkdirSync(normalized.outputDirectory, { recursive: true, mode: 0o700 });
  const targets = requestedFrameTargets(normalized),
    evidence = buildNativeFrameEvidence(normalized, targets);
  verifyNativeFrameEvidence(evidence, normalized.language, targets);
  assertNativeFrameFontContext(options.fontContext, captureFontEnvironment(normalized.root));
  const evidencePath = path.join(options.outputDirectory, "native-frame-evidence.json");
  fs.writeFileSync(evidencePath, `${JSON.stringify(evidence, null, 2)}\n`, {
    flag: "wx",
    mode: 0o600,
  });
  return evidence;
}
export async function scoreNativeFramePaintProjection(
  pairs: readonly ReferencePair[],
  evidence: NativeFrameScoreInput,
  comparisonDirectory: string,
  theme: "dark" | "light",
  magick: MagickOps,
): Promise<PaintProjectedReferenceRun> {
  const rows = new Map(evidence.rows.map((row) => [row.slug, row]));
  const nativePairs = pairs
    .filter((pair) => isPaintProjectedReferenceTargetSlug(pair.slug))
    .map((pair) => {
      const row = rows.get(pair.slug);
      if (row === undefined) throw new Error(`Missing native frame row: ${pair.slug}`);
      if (
        path.resolve(row.inputSvg.path) !== path.resolve(pair.katanaSvgPath) ||
        row.inputSvg.sha256 !== fileSha256(pair.katanaSvgPath)
      ) {
        throw new Error(`Native frame input SVG is not the current candidate: ${pair.slug}`);
      }
      if (
        path.resolve(row.sourcePng.path) !== path.resolve(pair.katanaPath) ||
        row.sourcePng.sha256 !== fileSha256(pair.katanaPath)
      ) {
        throw new Error(`Native frame source PNG is not the current candidate: ${pair.slug}`);
      }
      return { ...pair, katanaPath: row.png.path };
    });
  const expectedCount =
    evidence.language === "ja"
      ? PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA.length
      : NATIVE_FRAME_TARGETS.length;
  if (nativePairs.length !== expectedCount) {
    throw new Error("Native frame scoring does not contain the exact target inventory");
  }
  magick.prepare();
  return scorePaintProjectedReferenceTargets(nativePairs, comparisonDirectory, theme, magick);
}

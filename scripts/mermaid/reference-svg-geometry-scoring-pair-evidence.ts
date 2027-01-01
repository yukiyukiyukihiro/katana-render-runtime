import { fileSha256 } from "./mermaid-pair-manifest";
import type {
  PaintProjectedReferenceRecord,
  rasterizePaintProjectedReferenceBatch,
} from "./neutral-svg-browser-rasterizer";
import type { MagickOps, PaintProjectedImageComparison } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import {
  compareSvgGeometryForNeutralRaster,
  PAINT_PROJECTED_REFERENCE_POLICY,
  prepareNeutralSvg,
} from "./reference_svg_geometry";
import {
  EVIDENCE_SCHEMA,
  RENDERER,
  type ScoredPaintProjectedPair,
  STRUCTURAL_POLICY,
} from "./reference-svg-geometry-scoring-paint-projected-score";
export function compareTargetPairs(
  pairs: ReferencePair[],
  sources: Map<string, { official: string; candidate: string }>,
  records: PaintProjectedReferenceRecord[],
  magick: MagickOps,
  outputDirectory: string,
): ScoredPaintProjectedPair[] {
  return pairs.map((pair) => compareTargetPair(pair, sources, records, magick, outputDirectory));
}
function compareTargetPair(
  pair: ReferencePair,
  sources: Map<string, { official: string; candidate: string }>,
  records: PaintProjectedReferenceRecord[],
  magick: MagickOps,
  outputDirectory: string,
): ScoredPaintProjectedPair {
  const source = sources.get(pair.slug),
    rendered = recordFor(records, pair.slug);
  if (source === undefined) throw new Error(`Paint projection source is missing: ${pair.slug}`);
  const structuralIntegrity = compareSvgGeometryForNeutralRaster(
    prepareNeutralSvg(source.official),
    prepareNeutralSvg(source.candidate),
  );
  if (rendered.officialPaintVisibilitySha256 !== rendered.paintVisibilitySha256) {
    structuralIntegrity.accepted = false;
    structuralIntegrity.reasons.push("computed-paint-visibility");
  }
  const projectedMetrics = magick.comparePaintProjectedImages(
    rendered.projectedReferencePngPath,
    rendered.candidatePngPath,
    outputDirectory,
    pair.slug,
  );
  return pairEvidence(pair, rendered, structuralIntegrity, projectedMetrics);
}
function pairEvidence(
  pair: ReferencePair,
  rendered: PaintProjectedReferenceRecord,
  structuralIntegrity: ScoredPaintProjectedPair["structuralIntegrity"],
  projectedMetrics: PaintProjectedImageComparison,
): ScoredPaintProjectedPair {
  return {
    slug: pair.slug,
    structuralIntegrity,
    official: {
      svgPath: rendered.officialSvgPath,
      svgSha256: rendered.officialSvgSha256,
      sourcePngPath: rendered.officialPngPath,
      sourcePngSha256: rendered.officialPngSha256,
    },
    candidate: {
      svgPath: rendered.candidateSvgPath,
      svgSha256: rendered.candidateSvgSha256,
      sourcePngPath: rendered.candidatePngPath,
      sourcePngSha256: rendered.candidatePngSha256,
    },
    projectedReference: {
      svgPath: rendered.projectedReferenceSvgPath,
      svgSha256: rendered.projectedReferenceSvgSha256,
      pngPath: rendered.projectedReferencePngPath,
      pngSha256: rendered.projectedReferencePngSha256,
      width: rendered.width,
      height: rendered.height,
      candidateCaptureViewport: rendered.candidateCaptureViewport,
      officialCaptureViewport: rendered.officialCaptureViewport,
      graphicsElementCount: rendered.graphicsElementCount,
      paintVisibilitySha256: rendered.paintVisibilitySha256,
    },
    projectedMetrics,
  };
}
function recordFor(
  records: PaintProjectedReferenceRecord[],
  slug: string,
): PaintProjectedReferenceRecord {
  const matches = records.filter((record) => record.slug === slug);
  if (matches.length !== 1 || matches[0] === undefined) {
    throw new Error(`Paint projected reference record is missing or duplicated: ${slug}`);
  }
  return matches[0];
}
export function buildEvidence(
  rendered: Awaited<ReturnType<typeof rasterizePaintProjectedReferenceBatch>>,
  pairs: ScoredPaintProjectedPair[],
) {
  return {
    schema: EVIDENCE_SCHEMA,
    policy: PAINT_PROJECTED_REFERENCE_POLICY,
    structuralPolicy: STRUCTURAL_POLICY,
    renderer: RENDERER,
    host: { platform: process.platform, arch: process.arch },
    browser: {
      version: rendered.browserVersion,
      executablePath: rendered.browserExecutablePath,
      executableSha256: rendered.browserExecutableSha256,
      captureViewportPolicy: rendered.policy,
      initialViewport: rendered.initialViewport,
    },
    pairs,
  };
}
export function assertPairSourcePins(pairs: ScoredPaintProjectedPair[]) {
  for (const pair of pairs) {
    for (const source of [pair.official, pair.candidate]) {
      if (
        fileSha256(source.svgPath) !== source.svgSha256 ||
        fileSha256(source.sourcePngPath) !== source.sourcePngSha256
      ) {
        throw new Error(`Paint projection source changed during comparison: ${pair.slug}`);
      }
    }
    if (
      fileSha256(pair.projectedReference.svgPath) !== pair.projectedReference.svgSha256 ||
      fileSha256(pair.projectedReference.pngPath) !== pair.projectedReference.pngSha256
    ) {
      throw new Error(`Paint projected reference changed during comparison: ${pair.slug}`);
    }
  }
}

import fs from "node:fs";
import path from "node:path";
import type { DiagramThemeName } from "./diagram_theme";
import { rasterizePaintProjectedReferenceBatch } from "./neutral-svg-browser-rasterizer";
import type { MagickOps } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import {
  isPaintProjectedReferenceTargetSlug,
  PAINT_PROJECTED_REFERENCE_POLICY,
} from "./reference_svg_geometry";
import { digest, prepareInputs } from "./reference-svg-geometry-scoring-paint-input";
import {
  assertCompleteLanguageTargetSet,
  type PaintProjectedReferenceRun,
  type PaintProjectedReferenceScore,
  type ScoredPaintProjectedPair,
} from "./reference-svg-geometry-scoring-paint-projected-score";
import {
  assertPairSourcePins,
  buildEvidence,
  compareTargetPairs,
} from "./reference-svg-geometry-scoring-pair-evidence";

export type {
  PaintProjectedReferenceRun,
  PaintProjectedReferenceScore,
} from "./reference-svg-geometry-scoring-paint-projected-score";
export async function scorePaintProjectedReferenceTargets(
  pairs: ReferencePair[],
  comparisonDirectory: string,
  theme: DiagramThemeName,
  magick: MagickOps,
): Promise<PaintProjectedReferenceRun> {
  const targets = pairs.filter((pair) => isPaintProjectedReferenceTargetSlug(pair.slug));
  assertCompleteLanguageTargetSet(pairs, targets);
  const outputDirectory = path.join(comparisonDirectory, "paint-projected-reference");
  const prepared = prepareInputs(targets, outputDirectory);
  const rendered = await rasterizePaintProjectedReferenceBatch(
    prepared.inputs,
    outputDirectory,
    theme,
  );
  const evidencePairs = compareTargetPairs(
    targets,
    prepared.sources,
    rendered.records,
    magick,
    outputDirectory,
  );
  assertPairSourcePins(evidencePairs);
  const evidence = buildEvidence(rendered, evidencePairs);
  const evidencePath = path.join(comparisonDirectory, "paint-projected-reference-evidence.json"),
    bytes = Buffer.from(`${JSON.stringify(evidence, null, 2)}\n`);
  fs.writeFileSync(evidencePath, bytes, { flag: "wx", mode: 0o600 });
  assertPairSourcePins(evidencePairs);
  const evidenceSha256 = digest(bytes);
  return {
    scores: new Map(
      evidencePairs.map((pair) => [pair.slug, scoreFromEvidence(pair, evidenceSha256)]),
    ),
    evidencePath,
    evidenceSha256,
    targetCount: targets.length,
  };
}
function scoreFromEvidence(
  pair: ScoredPaintProjectedPair,
  evidenceSha256: string,
): PaintProjectedReferenceScore {
  return {
    policy: PAINT_PROJECTED_REFERENCE_POLICY,
    score: pair.projectedMetrics.score,
    structuralIntegrityAccepted: pair.structuralIntegrity.accepted,
    reasons: pair.structuralIntegrity.reasons,
    maxTransformDelta: pair.structuralIntegrity.maxTransformDelta,
    fullCanvasRmseScore: pair.projectedMetrics.fullCanvasRmseScore,
    fullCanvasMaeScore: pair.projectedMetrics.fullCanvasMaeScore,
    contentRmseScore: pair.projectedMetrics.contentRmseScore,
    contentMaeScore: pair.projectedMetrics.contentMaeScore,
    width: pair.projectedMetrics.width,
    height: pair.projectedMetrics.height,
    roi: pair.projectedMetrics.roi,
    evidenceSha256,
  };
}

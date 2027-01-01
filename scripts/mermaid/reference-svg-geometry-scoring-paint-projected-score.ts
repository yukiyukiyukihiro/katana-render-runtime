import type { PaintProjectedReferenceRecord } from "./neutral-svg-browser-rasterizer";
import type { PaintProjectedImageComparison } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
import {
  assertCompletePaintProjectedTargetSlugs,
  type PAINT_PROJECTED_REFERENCE_POLICY,
} from "./reference_svg_geometry";
export const EVIDENCE_SCHEMA = "krr-mermaid-paint-projected-reference-evidence-v1";
export const STRUCTURAL_POLICY = "ordered-svg-tree-and-nonpaint-plus-computed-paint-visibility-v2";
export const RENDERER = "pinned-playwright-chromium-svg-capture-v1";
export interface PaintProjectedReferenceScore {
  policy: typeof PAINT_PROJECTED_REFERENCE_POLICY;
  score: number;
  structuralIntegrityAccepted: boolean;
  reasons: string[];
  maxTransformDelta: number;
  fullCanvasRmseScore: number;
  fullCanvasMaeScore: number;
  contentRmseScore: number;
  contentMaeScore: number;
  width: number;
  height: number;
  roi: PaintProjectedImageComparison["roi"];
  evidenceSha256: string;
}
export interface PaintProjectedReferenceRun {
  scores: Map<string, PaintProjectedReferenceScore>;
  evidencePath: string;
  evidenceSha256: string;
  targetCount: number;
}
export interface ScoredPaintProjectedPair {
  slug: string;
  structuralIntegrity: {
    accepted: boolean;
    reasons: string[];
    maxTransformDelta: number;
    signatureSha256: string;
  };
  official: { svgPath: string; svgSha256: string; sourcePngPath: string; sourcePngSha256: string };
  candidate: { svgPath: string; svgSha256: string; sourcePngPath: string; sourcePngSha256: string };
  projectedReference: {
    svgPath: string;
    svgSha256: string;
    pngPath: string;
    pngSha256: string;
    width: number;
    height: number;
    candidateCaptureViewport: PaintProjectedReferenceRecord["candidateCaptureViewport"];
    officialCaptureViewport: PaintProjectedReferenceRecord["officialCaptureViewport"];
    graphicsElementCount: number;
    paintVisibilitySha256: string;
  };
  projectedMetrics: PaintProjectedImageComparison;
}
export function assertCompleteLanguageTargetSet(pairs: ReferencePair[], targets: ReferencePair[]) {
  const slugs = targets.map((pair) => pair.slug);
  assertCompletePaintProjectedTargetSlugs(pairs.length, slugs);
}

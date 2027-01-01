import { createHash } from "node:crypto";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import { NATIVE_FRAME_TARGETS, type NativeFrameScoreInput } from "./native-frame-evidence";
import type {
  NeutralRasterInput,
  PaintProjectedReferenceInput,
} from "./neutral-svg-browser-rasterizer";
import type { MagickOps } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
export interface PaintProjectionScoreCase {
  title: string;
  label: string;
  pngPath: (fixture: PaintProjectionFixture) => string;
  passes: boolean;
}
export function createNativeShapeBridgeFixture(fixture: PaintProjectionFixture): {
  evidence: NativeFrameScoreInput;
  pairs: ReferencePair[];
  alteredPngs: ReadonlyMap<string, string>;
} {
  const svgPath = fixture.input.candidateSvgPath;
  const sourcePngPath = fixture.input.candidatePngPath;
  const alteredPngs = new Map<string, string>([
    [NATIVE_FRAME_TARGETS[1], fixture.missingLabelPngPath],
    [NATIVE_FRAME_TARGETS[2], fixture.missingEdgePngPath],
  ]);
  const rows = NATIVE_FRAME_TARGETS.map((slug) => {
    const png = alteredPngs.get(slug) ?? sourcePngPath;
    return {
      slug,
      inputSvg: { path: svgPath, sha256: fixture.input.candidateSvgSha256 },
      sourcePng: { path: sourcePngPath, sha256: fixture.input.candidatePngSha256 },
      png: { path: png, sha256: fileSha256(png) },
    };
  });
  return {
    alteredPngs,
    evidence: {
      language: "en",
      rows,
    },
    pairs: NATIVE_FRAME_TARGETS.map((slug) => ({
      slug,
      officialPath: fixture.input.officialPngPath,
      katanaPath: fixture.input.candidatePngPath,
      officialSvgPath: fixture.input.officialSvgPath,
      katanaSvgPath: svgPath,
    })),
  };
}
export interface PaintProjectionObservation {
  fixture: PaintProjectionFixture;
  projectedBrowser: { path: string; sha256: string };
  neutralBrowser: { path: string; sha256: string };
  projectedReferencePngPath: string;
  neutralOfficialPngPath: string;
  neutralCandidatePngPath: string;
  magick: MagickOps;
  projectedDirectory: string;
  neutralDirectory: string;
}
export function requirePaintProjectionObservation(
  observation: PaintProjectionObservation | undefined,
): PaintProjectionObservation {
  if (observation === undefined) throw new Error("Paint projection fixture was not initialized");
  return observation;
}
export function projectionOutput(
  input: PaintProjectedReferenceInput,
  output: string,
  slug: string,
): PaintProjectedReferenceInput {
  return {
    ...input,
    slug,
    outputSvgPath: path.join(output, `${slug}-reference.svg`),
    outputPngPath: path.join(output, `${slug}-reference.png`),
  };
}
export interface PaintProjectionFixture {
  input: PaintProjectedReferenceInput;
  neutralOfficial: NeutralRasterInput;
  neutralCandidate: NeutralRasterInput;
  missingLabelPngPath: string;
  missingEdgePngPath: string;
}
export function paintProjectionPaths(root: string) {
  const slug = "08-04-c4-component";
  return {
    slug,
    officialSvgPath: path.join(root, "official.svg"),
    candidateSvgPath: path.join(root, "candidate.svg"),
    officialPngPath: path.join(root, "official.png"),
    candidatePngPath: path.join(root, "candidate.png"),
    missingLabelPngPath: path.join(root, "candidate-missing-label.png"),
    missingEdgePngPath: path.join(root, "candidate-missing-edge.png"),
  };
}
export function hashText(value: string): string {
  return createHash("sha256").update(value).digest("hex");
}

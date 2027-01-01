import fs from "node:fs";
import path from "node:path";
import type { PaintProjectedReferenceEvidence } from "./managed-full-compare-results";
import { fileSha256 } from "./mermaid-pair-manifest";
import type { verifyNativeFrameEvidence } from "./native-frame-evidence";
import type { NativeProductPaintReference } from "./native-product-score";
export function assertPaintProjectedReferenceFilePins(
  evidence: PaintProjectedReferenceEvidence,
  comparisonDirectory: string,
  officialDirectory: string,
  candidatePngDirectory: string,
  candidateSvgDirectory: string,
  projectedDirectory = comparisonDirectory,
  candidatePngBySlug?: ReadonlyMap<string, { path: string; sha256: string }>,
) {
  const derivativeDirectory = path.join(projectedDirectory, "paint-projected-reference");
  for (const pair of evidence.pairs) {
    const stem = pair.slug;
    assertPinnedFile(
      pair.official.svgPath,
      path.join(officialDirectory, `${stem}.svg`),
      pair.official.svgSha256,
    );
    assertPinnedFile(
      pair.official.sourcePngPath,
      path.join(officialDirectory, `${stem}.png`),
      pair.official.sourcePngSha256,
    );
    assertPinnedFile(
      pair.candidate.svgPath,
      path.join(candidateSvgDirectory, `${stem}.svg`),
      pair.candidate.svgSha256,
    );
    const candidatePng = candidatePngBySlug?.get(stem);
    assertPinnedFile(
      pair.candidate.sourcePngPath,
      candidatePng?.path ?? path.join(candidatePngDirectory, `${stem}.png`),
      candidatePng?.sha256 ?? pair.candidate.sourcePngSha256,
    );
    assertPinnedFile(
      pair.projectedReference.svgPath,
      path.join(derivativeDirectory, `${stem}-reference.svg`),
      pair.projectedReference.svgSha256,
    );
    assertPinnedFile(
      pair.projectedReference.pngPath,
      path.join(derivativeDirectory, `${stem}-reference.png`),
      pair.projectedReference.pngSha256,
    );
  }
  assertPinnedFile(
    evidence.browser.executablePath,
    evidence.browser.executablePath,
    evidence.browser.executableSha256,
  );
}
export function assertProjectedEvidenceEnvelope(contextValue: unknown, evidencePath: string) {
  if (typeof contextValue !== "object" || contextValue === null) {
    throw new Error("Paint-projected reference report context is invalid");
  }
  const evidenceRef = Reflect.get(contextValue, "paintProjectedReferenceEvidence");
  if (
    typeof evidenceRef !== "object" ||
    evidenceRef === null ||
    Reflect.get(evidenceRef, "path") !== path.basename(evidencePath) ||
    Reflect.get(evidenceRef, "sha256") !== fileSha256(evidencePath)
  ) {
    throw new Error("Paint-projected reference evidence differs from the score context pin");
  }
}
function assertPinnedFile(actualPath: string, expectedPath: string, expectedSha256: string) {
  const resolved = path.resolve(actualPath);
  if (resolved !== path.resolve(expectedPath))
    throw new Error(`Paint-projected reference path differs: ${actualPath}`);
  const stat = fs.lstatSync(resolved);
  if (!stat.isFile() || stat.isSymbolicLink() || fileSha256(resolved) !== expectedSha256) {
    throw new Error(`Paint-projected reference file pin differs: ${resolved}`);
  }
}
export function buildNativePaintReferences(
  evidence: PaintProjectedReferenceEvidence,
  frames: ReturnType<typeof verifyNativeFrameEvidence>["rows"],
  evidenceSha256: string,
): ReadonlyMap<string, NativeProductPaintReference> {
  const framesBySlug = new Map(frames.map((frame) => [frame.slug, frame]));
  return new Map(
    evidence.pairs.map((pair) => {
      const frame = framesBySlug.get(pair.slug);
      if (frame === undefined) {
        throw new Error(`Missing native frame for projected reference: ${pair.slug}`);
      }
      if (
        path.resolve(pair.candidate.sourcePngPath) !== path.resolve(frame.png.path) ||
        pair.candidate.sourcePngSha256 !== frame.png.sha256
      ) {
        throw new Error(`Projected candidate PNG is not the native frame: ${pair.slug}`);
      }
      return [
        pair.slug,
        {
          projectedPng: {
            path: pair.projectedReference.pngPath,
            sha256: pair.projectedReference.pngSha256,
          },
          officialPngSha256: pair.official.sourcePngSha256,
          actualPngSha256: frame.png.sha256,
          evidenceSha256,
        },
      ] as const;
    }),
  );
}
export function nativeProductContext(
  expectedSlugCount: number,
  evidencePath: string,
  evidenceSha256: string,
) {
  return {
    mode: "strictVendorOriginal" as const,
    scope: "formal" as const,
    expectedSlugCount,
    emptySlugCount: 0 as const,
    scoreThreshold: 99 as const,
    formalAccepted: false as const,
    independentGold: false as const,
    comparisonRole: "native-product" as const,
    scoreSemantics:
      "actual-png-paint-aligned-rgb-channel-edge-support-v2+paint-projected-reference-v1" as const,
    paintProjectedReferenceEvidence: { path: path.basename(evidencePath), sha256: evidenceSha256 },
  };
}

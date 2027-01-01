import fs from "node:fs";
import path from "node:path";
import type { LanguageName } from "./managed-full-compare-input";
import { readJson } from "./managed-full-compare-language-acceptance";
import {
  assertPaintProjectedReferenceFilePins,
  buildNativePaintReferences,
  nativeProductContext,
} from "./managed-full-compare-language-paint-projected-reference-file";
import {
  parsePaintProjectedReferenceEvidence,
  validateLanguageScoreEvidence,
} from "./managed-full-compare-results";
import { fileSha256 } from "./mermaid-pair-manifest";
import type {
  scoreNativeFramePaintProjection,
  verifyNativeFrameEvidence,
} from "./native-frame-evidence";
import { type NativeProductDimensionFailure, scoreNativeProductRows } from "./native-product-score";
import { MagickOps } from "./reference_image_ops";
import type { ReferencePair } from "./reference_pair_repository";
export function requireNativeProductScoreEvidence(
  score: ReturnType<typeof validateLanguageScoreEvidence> | undefined,
): ReturnType<typeof validateLanguageScoreEvidence> {
  if (score === undefined) {
    throw new Error("Formal Mermaid comparison requires native product score evidence");
  }
  return score;
}
export function writeNativeProductScores(
  language: LanguageName,
  slugs: readonly string[],
  pairs: ReferencePair[],
  frames: ReturnType<typeof verifyNativeFrameEvidence>["rows"],
  projected: Awaited<ReturnType<typeof scoreNativeFramePaintProjection>>,
  comparisonDirectory: string,
  inventory: unknown,
): ReturnType<typeof validateLanguageScoreEvidence> {
  const output = buildNativeProductComparison(
    pairs,
    frames,
    projected,
    comparisonDirectory,
    slugs.length,
    inventory,
  );
  return validateLanguageScoreEvidence(
    language,
    [...slugs],
    output.scores,
    inventory,
    output.context,
    parsePaintProjectedReferenceEvidence(readJson(output.evidencePath)),
    {
      role: "native-product",
      pngSha256BySlug: new Map(frames.map((frame) => [frame.slug, frame.png.sha256])),
    },
    output.failures,
  );
}
function buildNativeProductComparison(
  pairs: ReferencePair[],
  frames: ReturnType<typeof verifyNativeFrameEvidence>["rows"],
  projected: Awaited<ReturnType<typeof scoreNativeFramePaintProjection>>,
  comparisonDirectory: string,
  expectedSlugCount: number,
  inventory: unknown,
) {
  const directory = path.join(comparisonDirectory, "native-product-comparison");
  fs.mkdirSync(directory, { mode: 0o700 });
  if (fileSha256(projected.evidencePath) !== projected.evidenceSha256) {
    throw new Error("Native projected reference evidence differs from its score pin");
  }
  const projectedEvidence = parsePaintProjectedReferenceEvidence(readJson(projected.evidencePath));
  const nativePngBySlug = new Map(frames.map((frame) => [frame.slug, frame.png]));
  assertPaintProjectedReferenceFilePins(
    projectedEvidence,
    directory,
    path.dirname(pairs[0]?.officialPath ?? directory),
    path.dirname(pairs[0]?.katanaPath ?? directory),
    path.dirname(pairs[0]?.katanaSvgPath ?? directory),
    path.dirname(projected.evidencePath),
    nativePngBySlug,
  );
  const projectedReferences = buildNativePaintReferences(
    projectedEvidence,
    frames,
    projected.evidenceSha256,
  );
  const magickDirectory = path.join(directory, "magick"),
    scoreBatch = scoreNativeProductRows(
      pairs,
      frames,
      projected.scores,
      projectedReferences,
      new MagickOps(magickDirectory, null, "dark"),
      magickDirectory,
    ),
    evidencePath = path.join(directory, "paint-projected-reference-evidence.json"),
    context = nativeProductContext(expectedSlugCount, evidencePath, projected.evidenceSha256);
  fs.copyFileSync(projected.evidencePath, evidencePath, fs.constants.COPYFILE_EXCL);
  writeNativeProductFiles(directory, scoreBatch.scores, scoreBatch.failures, inventory, context);
  return { scores: scoreBatch.scores, failures: scoreBatch.failures, evidencePath, context };
}
function writeNativeProductFiles(
  directory: string,
  scores: ReturnType<typeof scoreNativeProductRows>["scores"],
  failures: NativeProductDimensionFailure[],
  inventory: unknown,
  context: ReturnType<typeof nativeProductContext>,
): void {
  for (const [name, value] of [
    ["scores.json", scores],
    ["failures.json", failures],
    ["fixture-inventory.json", inventory],
    ["reference-context.json", context],
  ] as const) {
    fs.writeFileSync(path.join(directory, name), `${JSON.stringify(value, null, 2)}\n`, {
      flag: "wx",
      mode: 0o600,
    });
  }
}

import path from "node:path";
import type {
  FixtureSourcePin,
  LanguageName,
  ManagedFullCompareRequest,
} from "./managed-full-compare-input";
import {
  createEmptyDirectory,
  type FilePin,
  type LanguageAcceptance,
  type ManagedStep,
  readJson,
} from "./managed-full-compare-language-acceptance";
import {
  requireNativeProductScoreEvidence,
  writeNativeProductScores,
} from "./managed-full-compare-language-build-native-product-comparison";
import { filePin } from "./managed-full-compare-language-candidate-fixture-argument-pairs";
import type { validateLanguageScoreEvidence } from "./managed-full-compare-results";
import { prepareLanguage } from "./managed-language-inputs";
import { renderLanguage } from "./managed-language-render";
import { scoreLanguage } from "./managed-language-score";
import { scoreNativeFramePaintProjection } from "./native-frame-evidence";
import { MagickOps } from "./reference_image_ops";
export async function runManagedLanguage(
  request: ManagedFullCompareRequest,
  language: LanguageName,
  buildReceiptPath: string,
  binaryPath: string,
  outputRoot: string,
  steps: ManagedStep[],
  expectedFixtureSources: FixtureSourcePin[],
): Promise<LanguageAcceptance> {
  const context = renderLanguage(
    prepareLanguage(
      request,
      language,
      buildReceiptPath,
      binaryPath,
      outputRoot,
      steps,
      expectedFixtureSources,
    ),
  );
  const score = scoreLanguage(context);
  const {
    input,
    svgDirectory,
    rasterPairs,
    rasterEvidence,
    rasterReceipt,
    bindingConfig,
    comparisonDirectory,
    inventory,
    slugs,
    nativeFrameEvidence,
    nativeEvidenceValue,
    buildProof,
  } = context;
  let nativeFrameComparison: FilePin | undefined;
  let nativeProductComparison: FilePin | undefined;
  let nativeProductFailures: FilePin | undefined;
  let nativeProductScore: ReturnType<typeof validateLanguageScoreEvidence> | undefined;
  let nativeFrameAccepted = true;
  if (nativeEvidenceValue !== undefined) {
    const nativePairs = slugs.map((slug) => ({
      slug,
      officialPath: path.join(input.officialPairDirectory, `${slug}.png`),
      katanaPath: path.join(rasterPairs, `${slug}.png`),
      officialSvgPath: path.join(input.officialPairDirectory, `${slug}.svg`),
      katanaSvgPath: path.join(svgDirectory, `${slug}.svg`),
    }));
    const nativeProjectionDirectory = path.join(
      comparisonDirectory,
      "native-frame-paint-projection",
    );
    createEmptyDirectory(nativeProjectionDirectory);
    const nativeComparison = await scoreNativeFramePaintProjection(
      nativePairs,
      nativeEvidenceValue,
      nativeProjectionDirectory,
      "dark",
      new MagickOps(path.join(comparisonDirectory, "native-frame-paint-magick"), null, "dark"),
    );
    nativeFrameAccepted = [...nativeComparison.scores.values()].every(
      (row) => row.score >= 99 && row.structuralIntegrityAccepted,
    );
    nativeProductScore = writeNativeProductScores(
      language,
      slugs,
      nativePairs,
      nativeEvidenceValue.rows,
      nativeComparison,
      comparisonDirectory,
      readJson(path.join(comparisonDirectory, "fixture-inventory.json")),
    );
    nativeProductComparison = filePin(
      path.join(comparisonDirectory, "native-product-comparison", "scores.json"),
    );
    nativeProductFailures = filePin(
      path.join(comparisonDirectory, "native-product-comparison", "failures.json"),
    );
    nativeFrameComparison = filePin(nativeComparison.evidencePath);
  }
  const requiredNativeProductScore = requireNativeProductScoreEvidence(nativeProductScore);
  return {
    language,
    fixtureCount: score.fixtureCount,
    minimumScore: Math.min(score.minimumScore, requiredNativeProductScore.minimumScore),
    accepted: score.accepted && nativeFrameAccepted && requiredNativeProductScore.accepted,
    failedScores: [...score.scores, ...requiredNativeProductScore.scores]
      .filter((row) => !row.passed || row.score < 99)
      .map(({ slug, score, minScore }) => ({ slug, score, minScore })),
    failures: requiredNativeProductScore.failures,
    fixtureSources: inventory.sources,
    buildReceipt: buildReceiptPath,
    nativeBindings: filePin(path.join(svgDirectory, "render-bindings.json")),
    rasterReceipt: filePin(rasterReceipt),
    rasterProcessEvidence: filePin(rasterEvidence),
    comparison: filePin(path.join(comparisonDirectory, "scores.json")),
    bindingConfig: filePin(bindingConfig),
    nativeFrameBuildProof: filePin(buildProof.stdoutPath),
    ...(nativeFrameEvidence === undefined ? {} : { nativeFrameEvidence }),
    ...(nativeFrameComparison === undefined ? {} : { nativeFrameComparison }),
    ...(nativeProductComparison === undefined ? {} : { nativeProductComparison }),
    ...(nativeProductFailures === undefined ? {} : { nativeProductFailures }),
  };
}

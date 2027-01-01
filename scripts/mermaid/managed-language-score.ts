import path from "node:path";
import { readJson, runStep } from "./managed-full-compare-language-acceptance";
import {
  assertWriterResponse,
  type BindingResponse,
} from "./managed-full-compare-language-candidate-fixture-argument-pairs";
import {
  expectedGeometrySlugs,
  runScoringStep,
} from "./managed-full-compare-language-capture-native-frame";
import {
  assertPaintProjectedReferenceFilePins,
  assertProjectedEvidenceEnvelope,
} from "./managed-full-compare-language-paint-projected-reference-file";
import { parseChildJson, requireScoreProcessOutcome } from "./managed-full-compare-process";
import {
  parsePaintProjectedReferenceEvidence,
  validateLanguageScoreEvidence,
} from "./managed-full-compare-results";
import type { prepareLanguage } from "./managed-language-inputs";
import { fileSha256 } from "./mermaid-pair-manifest";
export function scoreLanguage(context: ReturnType<typeof prepareLanguage>) {
  const {
    request,
    language,
    outputRoot,
    steps,
    input,
    svgDirectory,
    candidateFixtures,
    rasterPairs,
    rasterEvidence,
    rasterReceipt,
    bindingConfig,
    comparisonDirectory,
    slugs,
  } = context;
  const binding = runStep(request, outputRoot, steps, `${language}-comparison-binding`, [
    request.tools.bun.path,
    "run",
    "scripts/mermaid/raster-comparison-binding.ts",
    "--trusted-repository-root",
    request.repositoryRoot,
    "--fixtures",
    candidateFixtures,
    "--config",
    bindingConfig,
    "--official-receipt",
    input.officialReceipt.path,
    "--official-receipt-sha256",
    input.officialReceipt.sha256,
    "--official-process-evidence",
    input.officialProcessEvidence.path,
    "--official-process-sha256",
    input.officialProcessEvidence.sha256,
    "--official-pair-directory",
    input.officialPairDirectory,
    "--candidate-receipt",
    rasterReceipt,
    "--candidate-receipt-sha256",
    fileSha256(rasterReceipt),
    "--candidate-process-evidence",
    rasterEvidence,
    "--candidate-process-sha256",
    fileSha256(rasterEvidence),
    "--candidate-pair-directory",
    rasterPairs,
  ]);
  const bindingResponse = parseChildJson<BindingResponse>(
    binding,
    "raster comparison binding writer",
  );
  assertWriterResponse(bindingResponse, bindingConfig, slugs, "binding");

  const scoring = runScoringStep(request, outputRoot, steps, `${language}-strict-score`, [
    request.tools.bun.path,
    "run",
    "scripts/mermaid/reference-compare.ts",
    "--official",
    input.officialPairDirectory,
    "--katana",
    rasterPairs,
    "--katana-svg-dir",
    svgDirectory,
    "--fixtures-dir",
    candidateFixtures,
    "--fixture-glob",
    "*.md",
    "--output",
    comparisonDirectory,
    "--theme",
    "dark",
    "--min-score",
    "99",
    "--reference-mode",
    "strictVendorOriginal",
    "--reference-scope",
    "formal",
    "--raster-binding-config",
    bindingConfig,
    "--raster-binding-config-sha",
    bindingResponse.sha256,
  ]);
  const contextPath = path.join(comparisonDirectory, "reference-context.json"),
    projectedEvidencePath = path.join(
      comparisonDirectory,
      "paint-projected-reference-evidence.json",
    ),
    contextValue = readJson(contextPath),
    projectedEvidence =
      expectedGeometrySlugs(slugs).length > 0
        ? parsePaintProjectedReferenceEvidence(readJson(projectedEvidencePath))
        : undefined;
  if (projectedEvidence !== undefined) {
    assertProjectedEvidenceEnvelope(contextValue, projectedEvidencePath);
    assertPaintProjectedReferenceFilePins(
      projectedEvidence,
      comparisonDirectory,
      input.officialPairDirectory,
      rasterPairs,
      svgDirectory,
    );
  }
  const score = validateLanguageScoreEvidence(
    language,
    slugs,
    readJson(path.join(comparisonDirectory, "scores.json")),
    readJson(path.join(comparisonDirectory, "fixture-inventory.json")),
    contextValue,
    projectedEvidence,
  );
  requireScoreProcessOutcome(scoring, score.accepted);

  return score;
}

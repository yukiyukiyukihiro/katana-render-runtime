import fs from "node:fs";
import path from "node:path";
import { fidelityThresholdForPhase } from "./fidelity-phase";
import { parseSuiteOptions } from "./fidelity-suite-collect-html-files";
import type { CaseResult, SuiteOptions } from "./fidelity-suite-options";
import { assertBinaryUnchanged, suiteScope } from "./fidelity-suite-run-probe";
import { runSuiteViewports } from "./fidelity-suite-run-viewport";
import {
  writeSuiteOutputs,
  writeVisualCatalogResults,
} from "./fidelity-suite-visual-feature-status";
import { sha256File } from "./reference-capture";
import { tocBinaryFromBuildReport, tocProbePath } from "./toc-fidelity";
import { captureWritingModeEvidence } from "./writing-mode-geometry-capture";

export {
  collectHtmlFiles,
  parseSuiteOptions,
  scopedOutputFilename,
  scrollPositionsMatch,
} from "./fidelity-suite-collect-html-files";
export type { SuiteOptions } from "./fidelity-suite-options";
export { assertBinaryUnchanged, runProbe } from "./fidelity-suite-run-probe";
export { validateViewportScrollCoverage } from "./fidelity-suite-viewport-scroll-coverage";
export { visualCaseStatus, visualFeatureStatus } from "./fidelity-suite-visual-feature-status";
export async function runSuite(options: SuiteOptions): Promise<CaseResult[]> {
  const phase = options.phase ?? "final";
  const threshold = fidelityThresholdForPhase(phase, options.minScore);
  const binarySha256 = sha256File(options.binary);
  const tocBinary = options.tocBuildReport
    ? tocBinaryFromBuildReport(options.tocBuildReport)
    : tocProbePath(options.binary);
  const tocBinarySha256 = fs.existsSync(tocBinary) ? sha256File(tocBinary) : null;
  const { scope, viewports } = suiteScope(options);
  fs.mkdirSync(path.join(options.output, "krr"), { recursive: true });
  const writingModeVerified = !options.input && options.tocBuildReport && tocBinarySha256;
  if (writingModeVerified) {
    await captureWritingModeEvidence(tocBinary, options.output);
    assertBinaryUnchanged(writingModeVerified, sha256File(tocBinary));
  }
  const results = await runSuiteViewports(options, binarySha256, tocBinarySha256, viewports);
  writeSuiteOutputs(
    options,
    phase,
    threshold,
    scope,
    viewports,
    binarySha256,
    tocBinarySha256,
    results,
  );
  if (!options.input)
    writeVisualCatalogResults(
      options.output,
      results,
      phase,
      threshold,
      scope,
      viewports,
      Boolean(writingModeVerified),
    );
  const passed = results.length > 0 && results.every((result) => result.passed);
  console.log(`cases: ${results.length}`);
  console.log(
    `minimum score: ${Math.min(...results.map((result) => result.score.score)).toFixed(2)}`,
  );
  console.log(`passed: ${passed}`);
  return results;
}
if (import.meta.main) {
  runSuite(parseSuiteOptions(process.argv.slice(2)))
    .then((results) => {
      process.exitCode = results.length > 0 && results.every((result) => result.passed) ? 0 : 1;
    })
    .catch((error) => {
      console.error(error instanceof Error ? error.message : error);
      process.exitCode = 1;
    });
}

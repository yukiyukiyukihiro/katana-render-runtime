import path from "node:path";
import { inputFiles } from "./fidelity-suite-collect-html-files";
import type { CaseResult, SuiteOptions, SuiteViewport, VIEWPORTS } from "./fidelity-suite-options";
import { assertBinaryUnchanged, runCase, runProbe } from "./fidelity-suite-run-probe";
import {
  failedCase,
  validateViewportScrollCoverage,
} from "./fidelity-suite-viewport-scroll-coverage";
import { assertExpectedInputSha, createCaptureBrowser, sha256File } from "./reference-capture";
import { measureScrollCoverage } from "./scroll-coverage";
import {
  compareTocCaptures,
  runTocProbe,
  type TocEntry,
  tocBinaryFromBuildReport,
  tocProbePath,
  validateTocEntries,
} from "./toc-fidelity";
export async function runSuiteViewports(
  options: SuiteOptions,
  binarySha256: string,
  tocBinarySha256: string | null,
  viewports: readonly SuiteViewport[],
): Promise<CaseResult[]> {
  const results: CaseResult[] = [];
  for (const input of inputFiles(options)) {
    for (const viewport of viewports) {
      assertBinaryUnchanged(binarySha256, sha256File(options.binary));
      results.push(...(await runViewport(options, input, viewport, tocBinarySha256)));
      assertBinaryUnchanged(binarySha256, sha256File(options.binary));
    }
  }
  return results;
}
async function runViewport(
  options: SuiteOptions,
  input: string,
  viewport: (typeof VIEWPORTS)[number],
  tocBinarySha256: string | null,
): Promise<CaseResult[]> {
  const fixture = path.basename(input, path.extname(input));
  const coverageDir = path.join(
    options.output,
    `${fixture}-${viewport.width}x${viewport.height}-coverage`,
  );
  const coverage = await measureScrollCoverage({
    htmlPath: input,
    viewport,
    outputDir: coverageDir,
  });
  if (coverage.entries.length > 0 && tocBinarySha256 === null) {
    throw new Error("Missing KRR TOC probe binary; provide --toc-build-report before comparison");
  }
  const probe = runProbe(
    options,
    input,
    path.join(options.output, "krr", fixture),
    viewport,
    coverage.scrolls,
  );
  assertExpectedInputSha(coverage.htmlSha256, probe.htmlSha256);
  const results: CaseResult[] = [];
  const captureBrowser = createCaptureBrowser();
  try {
    for (const { name, requested } of coverage.scrolls) {
      const krrScrollY = probe.scrolls.get(name);
      if (krrScrollY === undefined) throw new Error(`Missing KRR scroll sample: ${name}`);
      try {
        results.push(
          await runCase(
            options,
            input,
            viewport,
            requested,
            krrScrollY,
            probe.htmlSha256,
            captureBrowser,
          ),
        );
      } catch (error) {
        console.error(error instanceof Error ? error.message : error);
        results.push(
          failedCase(
            options,
            fixture,
            viewport,
            requested,
            krrScrollY,
            error instanceof Error ? error.message : String(error),
          ),
        );
      }
    }
  } finally {
    await captureBrowser.close();
  }
  validateViewportScrollCoverage(results, coverage.maxScrollY, viewport.height);
  results.push(
    ...runTocCases(
      options,
      input,
      viewport,
      fixture,
      coverage.entries,
      probe.htmlSha256,
      tocBinarySha256,
    ),
  );
  return results;
}
function runTocCases(
  options: SuiteOptions,
  input: string,
  viewport: (typeof VIEWPORTS)[number],
  fixture: string,
  chromeEntries: TocEntry[],
  htmlSha256: string,
  binarySha256: string | null,
): CaseResult[] {
  const reference = validateTocEntries(chromeEntries);
  if (reference.length === 0) return [];
  if (binarySha256 === null) throw new Error("Missing KRR TOC probe binary");
  const output = path.join(
    options.output,
    "krr-toc",
    `${fixture}-${viewport.width}x${viewport.height}`,
  );
  const entries = runTocProbe(
    options.tocBuildReport
      ? tocBinaryFromBuildReport(options.tocBuildReport)
      : tocProbePath(options.binary),
    input,
    output,
    viewport,
    htmlSha256,
    binarySha256,
  );
  return compareTocCaptures(reference, entries, options.minScore).map((result) => ({
    fixture: `${fixture}-toc-${result.destination}`,
    width: viewport.width,
    height: viewport.height,
    requestedScrollY: result.chromeScrollY,
    krrScrollY: result.krrScrollY,
    chromeScrollY: result.chromeScrollY,
    score: result.score,
    passed: result.passed,
    outputDir: result.outputDir,
    ...(result.error ? { error: result.error } : {}),
  }));
}

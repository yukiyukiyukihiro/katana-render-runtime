import path from "node:path";
import {
  type CaseResult,
  type SuiteOptions,
  scrollLabel,
  type VIEWPORTS,
} from "./fidelity-suite-options";
import { assertScrollCoverage } from "./scroll-coverage";
export function failedCase(
  options: SuiteOptions,
  fixture: string,
  viewport: (typeof VIEWPORTS)[number],
  scroll: number,
  krrScrollY: number,
  error: string,
): CaseResult {
  return {
    fixture,
    width: viewport.width,
    height: viewport.height,
    requestedScrollY: scroll,
    krrScrollY,
    chromeScrollY: -1,
    score: {
      score: 0,
      rmseScore: 0,
      maeScore: 0,
      minScore: options.minScore,
      passed: false,
      dimensions: { width: 0, height: 0 },
    },
    passed: false,
    outputDir: path.join(
      options.output,
      `${fixture}-${viewport.width}x${viewport.height}-scroll-${scrollLabel(scroll)}`,
    ),
    error,
  };
}
function retainScrollCoverageFailure(
  results: { passed: boolean; error?: string }[],
  error: unknown,
): void {
  const first = results[0];
  const message = error instanceof Error ? error.message : String(error);
  if (!first) throw new Error(message);
  first.passed = false;
  first.error = first.error ? `${first.error}; ${message}` : message;
}
export function validateViewportScrollCoverage(
  results: {
    chromeScrollY: number;
    krrScrollY: number;
    passed: boolean;
    error?: string;
  }[],
  maxScrollY: number,
  viewportHeight: number,
): void {
  try {
    assertScrollCoverage(
      results.map((result) => result.chromeScrollY),
      maxScrollY,
      viewportHeight,
    );
    assertScrollCoverage(
      results.map((result) => result.krrScrollY),
      maxScrollY,
      viewportHeight,
    );
  } catch (error) {
    retainScrollCoverageFailure(results, error);
  }
}

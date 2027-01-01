import fs from "node:fs";
import path from "node:path";
import { captureChrome, compareInteractionStates } from "./interaction-suite-compare-states";
import {
  INTERACTIONS,
  type InteractionReport,
  type InteractionSuiteOptions,
  type InteractionSuiteResult,
  parseInteractionOptions,
  sha256,
} from "./interaction-suite-options";

export { compareInteractionStates } from "./interaction-suite-compare-states";
export {
  type InteractionName,
  type InteractionReport,
  type InteractionState,
  type InteractionSuiteOptions,
  type InteractionSuiteResult,
  parseInteractionOptions,
} from "./interaction-suite-options";
export async function runInteractionSuite(
  options: InteractionSuiteOptions,
): Promise<InteractionSuiteResult> {
  const before = sha256(options.htmlPath);
  const chrome = await captureChrome(options);
  if (sha256(options.htmlPath) !== before)
    throw new Error("HTML input changed during interaction capture");
  if (!options.krrReport) throw new Error("KRR report is required for an independent comparison");
  const krr = JSON.parse(fs.readFileSync(options.krrReport, "utf8")) as InteractionReport;
  if (krr.inputSha256 !== before) throw new Error("KRR report input SHA does not match HTML input");
  const comparisons = compareInteractionStates(chrome.states, krr.states);
  const result = evaluateInteractionEvidence(
    comparisons,
    krr.performance,
    options.maxPerformanceMs,
  );
  fs.writeFileSync(
    path.join(options.outputDir, "scores.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
  return result;
}
export function evaluateInteractionEvidence(
  comparisons: InteractionSuiteResult["comparisons"],
  metrics: InteractionReport["performance"],
  maxPerformanceMs: number,
): InteractionSuiteResult {
  const matchedInteractions = Object.values(comparisons).filter((item) => item.passed).length;
  const performance = metrics ?? null;
  const performancePassed =
    performance === null
      ? null
      : Number.isFinite(performance.firstFrameMs) &&
        Number.isFinite(performance.closeMs) &&
        performance.firstFrameMs >= 0 &&
        performance.closeMs >= 0 &&
        performance.firstFrameMs + performance.closeMs < maxPerformanceMs;
  return {
    evidenceKind: "supplemental-interaction-regression",
    matchedInteractions,
    totalInteractions: INTERACTIONS.length,
    passed: matchedInteractions === INTERACTIONS.length && performancePassed === true,
    comparisons,
    performance,
    performancePassed,
  };
}
if (import.meta.main) {
  try {
    const result = await runInteractionSuite(parseInteractionOptions(Bun.argv.slice(2)));
    console.log(JSON.stringify(result));
    if (!result.passed) process.exitCode = 1;
  } catch (error) {
    console.error(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  }
}

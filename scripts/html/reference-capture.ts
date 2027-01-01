import fs from "node:fs";
import path from "node:path";
import { createCaptureBrowser, validateCaptureInputs } from "./reference-capture-browser";
import {
  assertExpectedInputSha,
  assertInputUnchanged,
  type CaptureOptions,
  parseOptions,
  type ScoreReport,
  scoreFromErrors,
  sha256File,
} from "./reference-capture-options";
import { type CaptureBrowser, compare, identify, writeDiff } from "./reference-capture-wait-assets";

export { createCaptureBrowser } from "./reference-capture-browser";
export {
  assertExpectedInputSha,
  assertInputUnchanged,
  type CaptureMode,
  type CaptureOptions,
  type ImageFailurePolicy,
  type ImageSize,
  parseMetricOutput,
  parseOptions,
  type ScoreReport,
  scoreFromErrors,
  sha256File,
} from "./reference-capture-options";
export {
  assertExactlyOneReportedInputSha,
  assertNoFailedAssets,
  type CaptureBrowser,
  collectFailedAssetResponses,
  failedAssetUrls,
  waitForAssets,
} from "./reference-capture-wait-assets";
export async function run(options: CaptureOptions): Promise<ScoreReport> {
  const captureBrowser = createCaptureBrowser();
  try {
    return await runWithCaptureBrowser(options, captureBrowser);
  } finally {
    await captureBrowser.close();
  }
}
export async function runWithCaptureBrowser(
  options: CaptureOptions,
  captureBrowser: CaptureBrowser,
): Promise<ScoreReport> {
  const htmlSha256Before = validateCaptureInputs(options);
  const browser = await captureBrowser.capture(options);
  const htmlSha256After = sha256File(options.htmlPath);
  assertInputUnchanged(htmlSha256Before, htmlSha256After);
  assertExpectedInputSha(options.expectedHtmlSha256, htmlSha256After);
  const report = compareImages(browser.capturePath, options.krrPath, options.minScore);
  writeDiff(browser.capturePath, options.krrPath, path.join(options.outputDir, "diff.png"));
  fs.writeFileSync(
    path.join(options.outputDir, "scores.json"),
    `${JSON.stringify(
      {
        ...report,
        input: {
          htmlPath: options.htmlPath,
          htmlSha256: htmlSha256After,
          krrPath: options.krrPath,
          krrSha256: sha256File(options.krrPath),
        },
        browser,
        viewport: { width: options.width, height: options.height, scale: options.scale },
        colorScheme: "light",
        mode: options.mode,
        scrollY: options.scrollY,
      },
      null,
      2,
    )}\n`,
  );
  console.log(`score: ${report.score.toFixed(2)} (minimum ${options.minScore.toFixed(2)})`);
  console.log(`capture: ${browser.capturePath}`);
  console.log(`diff: ${path.join(options.outputDir, "diff.png")}`);
  return report;
}
export function compareImages(chromePath: string, krrPath: string, minScore: number): ScoreReport {
  const capturedSize = identify(chromePath);
  const krrSize = identify(krrPath);
  if (capturedSize.width !== krrSize.width || capturedSize.height !== krrSize.height) {
    throw new Error(
      `PNG dimensions differ: Chrome ${capturedSize.width}x${capturedSize.height}, KRR ${krrSize.width}x${krrSize.height}`,
    );
  }
  const rmseError = compare("RMSE", chromePath, krrPath);
  const maeError = compare("MAE", chromePath, krrPath);
  const report = scoreFromErrors(rmseError, maeError, minScore);
  report.dimensions = capturedSize;
  return report;
}
if (import.meta.main) {
  run(parseOptions(process.argv.slice(2)))
    .then((report) => {
      process.exitCode = report.passed ? 0 : 1;
    })
    .catch((error: Error) => {
      console.error(error instanceof Error ? error.message : error);
      process.exitCode = 1;
    });
}

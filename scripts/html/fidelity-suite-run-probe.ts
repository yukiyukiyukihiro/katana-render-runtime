import fs from "node:fs";
import path from "node:path";
import { scrollPositionsMatch } from "./fidelity-suite-collect-html-files";
import {
  type CaseResult,
  type ProbeResult,
  SCROLLS,
  type SuiteOptions,
  type SuiteScope,
  type SuiteViewport,
  scrollLabel,
  VIEWPORTS,
} from "./fidelity-suite-options";
import {
  assertExactlyOneReportedInputSha,
  assertExpectedInputSha,
  assertInputUnchanged,
  type CaptureBrowser,
  type CaptureOptions,
  runWithCaptureBrowser,
  sha256File,
} from "./reference-capture";
export function runProbe(
  options: SuiteOptions,
  input: string,
  output: string,
  viewport: (typeof VIEWPORTS)[number],
  scrolls: ReadonlyArray<{ name: string; requested: number }> = SCROLLS,
): ProbeResult {
  const htmlSha256Before = sha256File(input);
  const binarySha256Before = sha256File(options.binary);
  const result = Bun.spawnSync([
    options.binary,
    "--input",
    input,
    "--output",
    output,
    "--width",
    String(viewport.width),
    "--height",
    String(viewport.height),
    "--scale",
    "1",
    ...scrolls.flatMap(({ requested }) => ["--scroll-y", String(requested)]),
  ]);
  if (result.exitCode !== 0)
    throw new Error(`KRR probe failed: ${new TextDecoder().decode(result.stderr)}`);
  assertBinaryUnchanged(binarySha256Before, sha256File(options.binary));
  const htmlSha256After = sha256File(input);
  assertInputUnchanged(htmlSha256Before, htmlSha256After);
  const actual = new Map<string, number>();
  const reportedHtmlSha256 = assertExactlyOneReportedInputSha(
    new TextDecoder().decode(result.stdout),
    htmlSha256After,
  );
  for (const line of new TextDecoder().decode(result.stdout).split(/\r?\n/)) {
    const match = line.match(/png=(\S+).*scroll_y=([-+]?\d+(?:\.\d+)?)/);
    if (!match?.[1] || !match[2]) continue;
    const requested = scrolls.find(({ requested }) =>
      match[1]?.includes(`scroll-${requested}.png`),
    );
    if (requested) actual.set(requested.name, Number(match[2]));
  }
  if (actual.size !== scrolls.length)
    throw new Error(`KRR probe did not report all scroll samples for ${input}`);
  return { scrolls: actual, htmlSha256: reportedHtmlSha256 };
}
export async function runCase(
  options: SuiteOptions,
  input: string,
  viewport: (typeof VIEWPORTS)[number],
  scroll: number,
  krrScrollY: number,
  expectedHtmlSha256: string,
  captureBrowser: CaptureBrowser,
): Promise<CaseResult> {
  const fixture = path.basename(input, path.extname(input));
  const outputDir = path.join(
    options.output,
    `${fixture}-${viewport.width}x${viewport.height}-scroll-${scrollLabel(scroll)}`,
  );
  const krrPath = path.join(
    options.output,
    "krr",
    fixture,
    `${viewport.width}x${viewport.height}-scale-1-scroll-${scroll}.png`,
  );
  const captureOptions: CaptureOptions = {
    htmlPath: input,
    krrPath,
    outputDir,
    width: viewport.width,
    height: viewport.height,
    scale: 1,
    mode: "scroll",
    scrollY: scroll,
    minScore: options.minScore,
    expectedHtmlSha256,
  };
  const score = await runWithCaptureBrowser(captureOptions, captureBrowser);
  const metadata = JSON.parse(fs.readFileSync(path.join(outputDir, "scores.json"), "utf8")) as {
    browser: { actualScrollY: number };
    input: { htmlSha256: string };
  };
  assertExpectedInputSha(expectedHtmlSha256, metadata.input.htmlSha256);
  const scrollMatches = scrollPositionsMatch(krrScrollY, metadata.browser.actualScrollY);
  const result: CaseResult = {
    fixture,
    width: viewport.width,
    height: viewport.height,
    requestedScrollY: scroll,
    krrScrollY,
    chromeScrollY: metadata.browser.actualScrollY,
    score,
    passed: score.passed && scrollMatches,
    outputDir,
  };
  const errors: string[] = [];
  if (!score.passed)
    errors.push(`score ${score.score.toFixed(2)} below ${score.minScore.toFixed(2)}`);
  if (!scrollMatches) {
    errors.push(`scroll mismatch: KRR ${krrScrollY}, Chrome ${metadata.browser.actualScrollY}`);
  }
  if (errors.length > 0) result.error = errors.join("; ");
  return result;
}
export function suiteScope(options: SuiteOptions): {
  scope: SuiteScope;
  viewports: readonly SuiteViewport[];
} {
  return options.viewport
    ? { scope: "partial", viewports: [options.viewport] }
    : { scope: "full", viewports: VIEWPORTS };
}
export function assertBinaryUnchanged(expected: string, actual: string): void {
  if (expected !== actual) throw new Error("KRR probe binary changed during capture");
}

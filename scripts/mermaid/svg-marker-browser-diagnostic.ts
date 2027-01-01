import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import {
  addCaseToSummary,
  addNativeFailureTotals,
  buildDiagnosticCase,
  createCategorySummary,
} from "./svg-marker-browser-diagnostic-build-case";
import type {
  DiagnosticCase,
  DiagnosticInputs,
  DiagnosticTotals,
  SvgMarkerBrowserDiagnosticOptions,
} from "./svg-marker-browser-diagnostic-capture-manifest";
import { loadDiagnosticInputs } from "./svg-marker-browser-diagnostic-load-inputs";
import { WIDTH } from "./svg-marker-browser-diagnostic-native-case";

export {
  parseCaptureManifest,
  type SvgMarkerBrowserDiagnosticOptions,
} from "./svg-marker-browser-diagnostic-capture-manifest";
export type { NativeDiagnosticCase } from "./svg-marker-browser-diagnostic-native-case";
export { parseNativeDiagnostics } from "./svg-marker-browser-diagnostic-native-diagnostics";
export { countRgbaDifferences, pixelsDiffer } from "./svg-marker-image";

function createDiagnosticReport(
  inputs: DiagnosticInputs,
  cases: DiagnosticCase[],
  categorySummary: ReturnType<typeof createCategorySummary>,
  totals: DiagnosticTotals,
): Record<string, unknown> {
  const nativeLoggedSampleCount = cases.reduce(
    (count, entry) => count + entry.nativeLoggedSampleCount,
    0,
  );
  const nativeBrowserMatchedSamples = cases.reduce(
    (count, entry) => count + entry.nativeBrowserMatchedSamples,
    0,
  );
  const browserUpstreamDifferingPixels = cases.reduce(
    (count, entry) => count + entry.browserUpstreamDifferingPixels,
    0,
  );
  return {
    schema: "krr-svg-marker-browser-diagnostic-v1",
    diagnosticOnly: true,
    fullNativePngComparison: inputs.nativeFailureArtifacts !== undefined,
    fullBrowserPngComparison: true,
    coverage: "logged-first-eight-differing-pixels-only",
    requestedWidth: WIDTH,
    caseCount: cases.length,
    categoryCounts: inputs.categoryCounts,
    nativeLoggedSamples: {
      compared: nativeLoggedSampleCount,
      matchingBrowser: nativeBrowserMatchedSamples,
      differingFromBrowser: nativeLoggedSampleCount - nativeBrowserMatchedSamples,
      casesWithAllSamplesMatchingBrowser: cases.filter(
        (entry) => entry.nativeBrowserMatchedSamples === entry.nativeLoggedSampleCount,
      ).length,
    },
    browserComparedWithUpstream: {
      scope: "full-image-rgba8",
      differingPixels: browserUpstreamDifferingPixels,
    },
    ...(inputs.nativeFailureArtifacts
      ? {
          nativeFailurePngComparison: {
            scope: "full-image-rgba8",
            caseCount: inputs.nativeFailureArtifacts.size,
            comparedWithUpstreamDifferingPixels: totals.nativeFailureVsReferencePixels,
            comparedWithBrowserDifferingPixels: totals.nativeFailureVsBrowserPixels,
            loggedSamplesCompared:
              totals.nativeFailureMatchedLoggedSamples +
              totals.nativeFailureMismatchedLoggedSamples,
            loggedSamplesMatching: totals.nativeFailureMatchedLoggedSamples,
            loggedSamplesDiffering: totals.nativeFailureMismatchedLoggedSamples,
            loggedStderrSamplesRemainLimited: true,
          },
        }
      : {}),
    categorySummary,
    cases,
  };
}
export function createSvgMarkerBrowserDiagnostic(
  options: SvgMarkerBrowserDiagnosticOptions,
): Record<string, unknown> {
  const inputs = loadDiagnosticInputs(options);
  const cases: DiagnosticCase[] = [];
  const categorySummary = createCategorySummary();
  const totals: DiagnosticTotals = {
    nativeFailureVsReferencePixels: 0,
    nativeFailureVsBrowserPixels: 0,
    nativeFailureMatchedLoggedSamples: 0,
    nativeFailureMismatchedLoggedSamples: 0,
  };
  for (const [index, entry] of inputs.inventory.cases.entries()) {
    const result = buildDiagnosticCase(index, entry, inputs);
    cases.push(result);
    addCaseToSummary(categorySummary, result);
    addNativeFailureTotals(totals, result);
  }
  return createDiagnosticReport(inputs, cases, categorySummary, totals);
}
export function writeDiagnosticExclusive(
  repoRoot: string,
  outputPath: string,
  report: unknown,
): void {
  const tmpRoot = fs.realpathSync(path.join(repoRoot, "tmp"));
  const resolved = path.resolve(repoRoot, outputPath);
  const parent = fs.realpathSync(path.dirname(resolved));
  const relativeParent = path.relative(tmpRoot, parent);
  if (
    !resolved.startsWith(`${tmpRoot}${path.sep}`) ||
    relativeParent.startsWith(`..${path.sep}`) ||
    relativeParent === ".." ||
    path.isAbsolute(relativeParent)
  ) {
    throw new Error("diagnostic output must be under tmp");
  }
  try {
    fs.writeFileSync(resolved, `${JSON.stringify(report, null, 2)}\n`, { flag: "wx" });
  } catch {
    throw new Error("diagnostic output already exists or cannot be created");
  }
}
if (import.meta.main) {
  try {
    const args = parseArgs({
      args: process.argv.slice(2),
      options: {
        repo: { type: "string", default: process.cwd() },
        "native-stderr": { type: "string" },
        "capture-manifest": { type: "string" },
        "native-failure-root": { type: "string" },
        output: { type: "string" },
      },
      strict: true,
    });
    const {
      repo,
      "native-stderr": nativeStderrPath,
      "capture-manifest": captureManifestPath,
      "native-failure-root": nativeFailureRoot,
      output,
    } = args.values;
    if (!nativeStderrPath || !captureManifestPath || !output) {
      throw new Error("missing arguments");
    }
    const report = createSvgMarkerBrowserDiagnostic({
      repoRoot: repo,
      nativeStderrPath,
      captureManifestPath,
      ...(nativeFailureRoot === undefined ? {} : { nativeFailureRoot }),
    });
    writeDiagnosticExclusive(fs.realpathSync(repo), output, report);
  } catch {
    console.error("SVG marker browser diagnostic failed");
    process.exitCode = 1;
  }
}

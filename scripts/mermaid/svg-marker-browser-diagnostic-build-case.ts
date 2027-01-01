import {
  type CaseImages,
  category,
  type DiagnosticCase,
  type DiagnosticInputs,
  type DiagnosticSample,
  type DiagnosticTotals,
} from "./svg-marker-browser-diagnostic-capture-manifest";
import {
  compareNativeFailureImages,
  readCaseImages,
} from "./svg-marker-browser-diagnostic-load-inputs";
import type { MarkerInput, NativePixel } from "./svg-marker-browser-diagnostic-native-case";
import { countRgbaDifferences, pixelsDiffer, rgbaAt } from "./svg-marker-image";
import type { NativeFailureArtifact } from "./svg-marker-native-artifact";

function compareLoggedSample(
  sample: NativePixel,
  images: CaseImages,
  width: number,
  nativeFailure: NativeFailureArtifact | undefined,
): DiagnosticSample {
  const browser = rgbaAt(images.browser, sample.x, sample.y, width);
  const upstream = rgbaAt(images.upstream, sample.x, sample.y, width);
  if (pixelsDiffer(sample.expected, upstream)) {
    throw new Error("native expected pixel differs from the pinned upstream PNG");
  }
  const base = {
    ...sample,
    browser,
    actualMatchesBrowser: !pixelsDiffer(sample.actual, browser),
    expectedMatchesBrowser: !pixelsDiffer(sample.expected, browser),
  };
  if (!nativeFailure) return base;
  const nativePixel = rgbaAt(nativeFailure.pixels, sample.x, sample.y, width);
  return {
    ...base,
    nativeFailureArtifact: nativePixel,
    actualMatchesNativeFailureArtifact: !pixelsDiffer(sample.actual, nativePixel),
  };
}
export function buildDiagnosticCase(
  index: number,
  entry: MarkerInput,
  inputs: DiagnosticInputs,
): DiagnosticCase {
  const capture = inputs.manifest.captures[index];
  const nativeSamples = inputs.nativeByInput.get(entry.input);
  if (!capture || !nativeSamples) throw new Error("marker evidence set is incomplete");
  const nativeFailure = inputs.nativeFailureArtifacts?.get(entry.input);
  if (inputs.nativeFailureArtifacts && !nativeFailure) {
    throw new Error("native failure artifact case is missing");
  }
  const { requestedWidth: width, requestedHeight: height } = entry;
  const images = readCaseImages(entry, capture, inputs);
  const nativeFailureComparison = compareNativeFailureImages(nativeFailure, images, width, height);
  const samples = nativeSamples.map((sample) =>
    compareLoggedSample(sample, images, width, nativeFailure),
  );
  const browserUpstreamDifferingPixels = countRgbaDifferences(
    images.browser,
    images.upstream,
    width,
    height,
  );
  const nativeBrowserMatchedSamples = samples.filter(
    (sample) => sample.actualMatchesBrowser,
  ).length;
  const nativeFailureMatchedSamples = samples.filter(
    (sample) => sample.actualMatchesNativeFailureArtifact,
  ).length;
  return {
    input: entry.input,
    category: category(entry.input),
    requestedWidth: width,
    requestedHeight: height,
    inputSha256: entry.inputSha256,
    upstreamPngSha256: entry.upstreamPngSha256,
    browserPngSha256: capture.png.sha256,
    ...(nativeFailure && nativeFailureComparison
      ? {
          nativeFailurePngObservedSha256: nativeFailure.pngSha256,
          nativeFailureMetadataDifferentPixels: nativeFailure.differentPixels,
          nativeFailureVsReferenceDifferingPixels: nativeFailureComparison.vsReference,
          nativeFailureVsBrowserDifferingPixels: nativeFailureComparison.vsBrowser,
          nativeFailureMatchedLoggedSamples: nativeFailureMatchedSamples,
          nativeFailureMismatchedLoggedSamples: samples.length - nativeFailureMatchedSamples,
        }
      : {}),
    nativeLoggedSampleCount: samples.length,
    nativeBrowserMatchedSamples,
    nativeBrowserMismatchedSamples: samples.length - nativeBrowserMatchedSamples,
    browserUpstreamDifferingPixels,
    samples,
  };
}
export function createCategorySummary(): Record<
  "context" | "marker" | "overflow",
  {
    cases: number;
    browserUpstreamDifferingPixels: number;
    nativeSamples: number;
    nativeBrowserMatches: number;
  }
> {
  const row = () => ({
    cases: 0,
    browserUpstreamDifferingPixels: 0,
    nativeSamples: 0,
    nativeBrowserMatches: 0,
  });
  return { context: row(), marker: row(), overflow: row() };
}
export function addCaseToSummary(
  summary: ReturnType<typeof createCategorySummary>,
  entry: DiagnosticCase,
): void {
  const row = summary[entry.category];
  row.cases += 1;
  row.browserUpstreamDifferingPixels += entry.browserUpstreamDifferingPixels;
  row.nativeSamples += entry.nativeLoggedSampleCount;
  row.nativeBrowserMatches += entry.nativeBrowserMatchedSamples;
}
export function addNativeFailureTotals(totals: DiagnosticTotals, entry: DiagnosticCase): void {
  totals.nativeFailureVsReferencePixels += entry.nativeFailureVsReferenceDifferingPixels ?? 0;
  totals.nativeFailureVsBrowserPixels += entry.nativeFailureVsBrowserDifferingPixels ?? 0;
  totals.nativeFailureMatchedLoggedSamples += entry.nativeFailureMatchedLoggedSamples ?? 0;
  totals.nativeFailureMismatchedLoggedSamples += entry.nativeFailureMismatchedLoggedSamples ?? 0;
}

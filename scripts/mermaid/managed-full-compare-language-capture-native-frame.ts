import path from "node:path";
import type { LanguageName, ManagedFullCompareRequest } from "./managed-full-compare-input";
import {
  commandTool,
  type FilePin,
  type ManagedStep,
  recordManagedStep,
} from "./managed-full-compare-language-acceptance";
import { filePin } from "./managed-full-compare-language-candidate-fixture-argument-pairs";
import { requireCommandSuccess, runManagedCommand } from "./managed-full-compare-process";
import { fileSha256 } from "./mermaid-pair-manifest";
import { readNativeFrameCaptureConfig } from "./native-frame-capture-context";
import {
  captureNativeFrameEvidence,
  type verifyNativeFrameEvidence,
} from "./native-frame-evidence";
import { isNeutralGeometryTargetSlug } from "./reference_svg_geometry";
export function runScoringStep(
  request: ManagedFullCompareRequest,
  outputRoot: string,
  steps: ManagedStep[],
  label: string,
  argv: string[],
) {
  const result = runManagedCommand(
    outputRoot,
    label,
    argv,
    request.repositoryRoot,
    commandTool(request, argv),
  );
  recordManagedStep(steps, result);
  if (
    result.spawnError !== null ||
    result.signal !== null ||
    ![0, 1].includes(result.exitCode ?? -1)
  ) {
    requireCommandSuccess(result);
  }
  return result;
}
export function captureNativeFrame(
  request: ManagedFullCompareRequest,
  language: LanguageName,
  capture: NonNullable<ManagedFullCompareRequest["languages"]["en"]["nativeFrameCapture"]>,
  svgDirectory: string,
  rasterDirectory: string,
  workspace: string,
  slugs: readonly string[],
): { evidence: ReturnType<typeof verifyNativeFrameEvidence>; pin: FilePin } {
  const config = readNativeFrameCaptureConfig(capture.config),
    captureDirectory = path.join(workspace, "native-frame"),
    evidence = captureNativeFrameEvidence({
      language,
      sourceSvgDirectory: svgDirectory,
      sourcePngDirectory: rasterDirectory,
      outputDirectory: captureDirectory,
      probeBinary: capture.probeBinary,
      runtime: request.runtime,
      sourceManifest: request.sourceManifest,
      config: capture.config,
      fontContext: capture.fontContext,
      root: request.repositoryRoot,
      scale: config.scale,
      scrollY: config.scrollY,
      slugs,
    });
  return { evidence, pin: filePin(path.join(captureDirectory, "native-frame-evidence.json")) };
}
export function assertNativeFrameInputs(
  evidence: ReturnType<typeof verifyNativeFrameEvidence>,
  svgDirectory: string,
  rasterDirectory: string,
  slugs: readonly string[],
): void {
  if (evidence.rows.length !== slugs.length)
    throw new Error("Native frame input inventory differs");
  for (const slug of slugs) {
    const row = evidence.rows.find((value) => value.slug === slug);
    if (row === undefined) throw new Error(`Missing native frame input: ${slug}`);
    const expectedSvg = path.resolve(svgDirectory, `${slug}.svg`),
      expectedPng = path.resolve(rasterDirectory, `${slug}.png`);
    if (row.inputSvg.path !== expectedSvg || fileSha256(expectedSvg) !== row.inputSvg.sha256) {
      throw new Error(`Native frame input differs from current candidate SVG: ${slug}`);
    }
    if (row.sourcePng.path !== expectedPng || fileSha256(expectedPng) !== row.sourcePng.sha256) {
      throw new Error(`Native frame source differs from current raster candidate: ${slug}`);
    }
  }
}
export function expectedGeometrySlugs(slugs: string[]): string[] {
  return slugs.filter(isNeutralGeometryTargetSlug);
}

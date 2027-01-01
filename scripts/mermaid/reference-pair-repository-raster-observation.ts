import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { sha256, type verifyMermaidPair } from "./mermaid-pair-manifest";
import type { RasterComparisonBinding } from "./raster-comparison-binding";
import type { JsonInput } from "./raster-json-input";
import type { RasterPairObservation, RasterRole } from "./raster-production-binding";
import type { CliParsedOptions } from "./reference_compare_options";
import {
  recordValue,
  stringValue,
} from "./reference-pair-repository-strict-official-source-provenance";
export function readRasterObservation(
  ctxOptions: CliParsedOptions,
  binding: RasterComparisonBinding,
  role: RasterRole,
  slug: string,
  manifest: ReturnType<typeof verifyMermaidPair> | undefined,
  directory: string,
  svgDirectory: string,
): RasterPairObservation {
  if (manifest === undefined) throw new Error(`Missing verified raster pair ${slug}`);
  const publishedManifest = JSON.parse(
    binding
      .readPairManifest(role, slug, path.join(directory, `${slug}.pair.json`))
      .toString("utf8"),
  ) as JsonInput;
  if (!isDeepStrictEqual(publishedManifest, manifest))
    throw new Error(`Raster pair manifest changed: ${role}/${slug}`);
  for (const asset of manifest.runtimeAssets) {
    const assetPath = binding.resolveRuntimeAsset(asset.path);
    if (sha256(binding.readObservedFile(assetPath)) !== asset.sha256) {
      throw new Error(`Raster runtime asset differs from manifest: ${asset.path}`);
    }
  }
  const sourceSvg = binding.readObservedFile(path.join(directory, `${slug}.svg`));
  const renderedSvg = binding.readObservedFile(path.join(directory, `${slug}.rendered.svg`));
  const png = binding.readObservedFile(path.join(directory, `${slug}.png`));
  if (role === "candidate") binding.readObservedFile(path.join(svgDirectory, `${slug}.svg`));
  if (ctxOptions.fixturesDir !== undefined)
    binding.readObservedFile(path.join(ctxOptions.fixturesDir, `${slug}.md`));
  const capture = binding.captureObservation(role, slug);
  const config = recordValue(manifest.config, "raster config");
  const rawSvgSha256 = rawRasterSvgSha(manifest, role);
  return {
    slug,
    role,
    sourceSvg,
    renderedSvg,
    png,
    publishedPng: binding.readObservedFile(path.join(directory, `${slug}.png`)),
    pngDimensions: manifest.png,
    config: manifest.config,
    manifest: {
      sourceSvgSha256: manifest.sourceSvgSha256,
      renderedSvgSha256: manifest.renderedSvgSha256,
      pngSha256: manifest.pngSha256,
      configSha256: manifest.configSha256,
    },
    rawSvgSha256,
    stageSvgSha256: manifest.renderedSvgSha256,
    canonicalSourceSha256: stringValue(config.canonicalSourceSha256, "canonical raster source SHA"),
    provenanceSha256: manifest.provenance.sha256,
    loadedSvgSha256: capture.loadedSvgSha256,
    capture: capture.capture,
  };
}
function rawRasterSvgSha(manifest: ReturnType<typeof verifyMermaidPair>, role: RasterRole): string {
  if (role === "candidate") return manifest.sourceSvgSha256;
  const document = recordValue(manifest.provenance.document, "raster provenance");
  const stages = recordValue(document.stages ?? null, "raster stages");
  const raw = recordValue(stages.rawMermaid ?? null, "raw raster stage");
  return stringValue(raw.sha256, "raw raster stage SHA");
}

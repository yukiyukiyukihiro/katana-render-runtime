import type { DiagramTheme } from "./diagram_theme";
import { sha256 } from "./mermaid-pair-manifest";
import { MermaidRuntimeScripts } from "./official-renderer-i18n";
import {
  configSourcePaths,
  type RendererOptions,
  type RenderFixture,
} from "./official-renderer-options";
import { writeOfficialRendererProvenance } from "./official-renderer-provenance";
import {
  mermaidConfig,
  normalizationRequest,
} from "./official-renderer-render-vendor-original-svg";
import type { MermaidSvgStages, PageHandle } from "./official-renderer-types";
import { resizeSvgCapture } from "./raster-capture-observation";
import { waitForStrictSvgExternalImages } from "./strict-svg-external-images";
export function writeRenderProvenance(
  ctxOptions: RendererOptions,
  ctxTheme: DiagramTheme,
  fixture: RenderFixture,
  stages: MermaidSvgStages,
  strict: boolean,
): string {
  const provenanceFixture = strict
    ? { ...fixture, source: fixture.canonicalSource ?? "" }
    : fixture;
  return writeOfficialRendererProvenance({
    outputDir: ctxOptions.outputDir,
    fixture: provenanceFixture,
    stages,
    themeName: ctxTheme.name,
    themeVariables: ctxTheme.variables(),
    mermaidConfig: mermaidConfig(ctxTheme),
    normalizationRequest: normalizationRequest(ctxTheme),
    mermaidJs: ctxOptions.mermaidJs,
    mermaidZenumlJs: ctxOptions.mermaidZenumlJs,
    runtimeScripts: runtimeScriptPaths(strict),
    configSourceFiles: configSourcePaths(strict),
    referenceMode: ctxOptions.referenceMode,
    referenceScope: ctxOptions.referenceScope,
  });
}
function runtimeScriptPaths(strict: boolean): string[] {
  return strict ? [] : [...MermaidRuntimeScripts.paths(), MermaidRuntimeScripts.zenumlBridgePath()];
}
export function resizeCapture(page: PageHandle, strict: boolean): Promise<void> {
  return resizeSvgCapture(page, strict, "officialFallback");
}
export function waitForSvgImages(page: PageHandle): Promise<void> {
  return waitForStrictSvgExternalImages(page);
}
export function captureConfig(
  ctxTheme: DiagramTheme,
  ctxOptions: RendererOptions,
  fixture: RenderFixture,
  preserveSvgBytes: boolean,
  strict: boolean,
  actualViewport: { width: number; height: number } | undefined,
) {
  if (strict && actualViewport === undefined) {
    throw new Error("Official viewport observation missing");
  }
  return {
    theme: ctxTheme.name,
    viewport: { ...(actualViewport ?? { width: 1520, height: 845 }), deviceScaleFactor: 1 },
    ...(strict ? { initialViewport: { width: 1520, height: 845, deviceScaleFactor: 1 } } : {}),
    captureResize: strict
      ? "raw-svg-viewbox-viewport-before-assignment-v1"
      : "svg-viewbox-or-dimensions-ceil-plus-24px-padding-v1",
    sourceFontUrls: strict ? [] : null,
    preserveSvgBytes,
    externalImageWaitPolicy: strict
      ? "svg-image-load-decode-positive-dimensions-and-frame-v2"
      : null,
    referenceMode: ctxOptions.referenceMode,
    referenceScope: ctxOptions.referenceScope,
    originalFenceLanguage: fixture.fenceLanguage ?? null,
    originalFenceSourceSha256: sha256(
      Buffer.from(fixture.originalFenceSource ?? fixture.source, "utf8"),
    ),
    canonicalSourceSha256: sha256(Buffer.from(fixture.canonicalSource ?? fixture.source, "utf8")),
    sourceAdapterPolicy:
      fixture.fenceLanguage === "zenuml" ? "zenuml-prefix-v1" : "mermaid-fence-lines-v1",
    sourceMarkdownSha256:
      fixture.markdown === undefined ? null : sha256(Buffer.from(fixture.markdown, "utf8")),
  };
}

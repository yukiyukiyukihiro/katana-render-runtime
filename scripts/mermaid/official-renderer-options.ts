import type { DiagramThemeName, MermaidThemeName } from "./diagram_theme";
import type { OfficialReferenceMode } from "./official-reference-mode";
import type { PlaywrightModule } from "./official-renderer-types";
import type { RasterProductionSession } from "./raster-production-session";
export class PlaywrightLoader {
  async load(): Promise<PlaywrightModule> {
    return (await import("playwright")) as PlaywrightModule;
  }
}
export interface RenderFixture {
  slug: string;
  source: string;
  title: string;
  originalFenceSource?: string;
  canonicalSource?: string;
  fenceLanguage?: "mermaid" | "zenuml";
  markdown?: string;
}
export interface MermaidNormalizationRequest {
  theme: MermaidThemeName;
  text: string;
  fill: string;
  stroke: string;
  arrow: string;
  source: string;
  background: string;
}
export interface RendererOptions {
  outputDir: string;
  mermaidJs: string;
  mermaidZenumlJs: string;
  theme: DiagramThemeName;
  referenceMode: OfficialReferenceMode;
  referenceScope: "formal" | "diagnostic";
  rasterSession?: RasterProductionSession;
  rasterSessionConfigPath?: string;
  rasterSessionConfigSha256?: string;
}
export function requireRasterSession(ctxOptions: RendererOptions) {
  if (ctxOptions.rasterSession === undefined)
    throw new Error("Strict official producer requires externally orchestrated raster session");
  return ctxOptions.rasterSession;
}
export function isStrictMode(ctxOptions: RendererOptions): boolean {
  return ctxOptions.referenceMode === "strictVendorOriginal";
}
export function configSourcePaths(strict: boolean): string[] {
  const shared = [
    "scripts/mermaid/official-renderer.ts",
    "scripts/mermaid/official-renderer-determinism.ts",
  ];
  return strict
    ? [
        ...shared,
        "scripts/mermaid/official-reference-mode.ts",
        "scripts/mermaid/raster-capture-observation.ts",
        "scripts/mermaid/strict-svg-external-images.ts",
        "scripts/mermaid/diagram_theme.ts",
        "scripts/mermaid/diagram_update_fixtures.ts",
      ]
    : [
        ...shared,
        "scripts/mermaid/official-renderer-i18n.ts",
        "scripts/mermaid/official-source-normalizer.ts",
        "scripts/mermaid/diagram_theme.ts",
      ];
}
export function rethrowLaunchError(error: Error): never {
  if (error.message.includes("Executable doesn't exist")) {
    throw new Error(
      "Playwright browser is missing. Run `just mermaid-diagram-browser-install` first.",
    );
  }
  throw error;
}

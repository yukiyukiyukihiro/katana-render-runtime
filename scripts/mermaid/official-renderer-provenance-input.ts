import type { MermaidThemeVariables } from "./diagram_theme";
import type { OfficialReferenceMode } from "./official-reference-mode";
import type { MermaidConfig, MermaidSvgStages } from "./official-renderer-types";
export interface RenderFixture {
  slug: string;
  source: string;
  canonicalSource?: string;
  title: string;
  originalFenceSource?: string;
  fenceLanguage?: "mermaid" | "zenuml";
  markdown?: string;
}
interface NormalizationRequest {
  theme: string;
  text: string;
  fill: string;
  stroke: string;
  arrow: string;
  source: string;
  background: string;
}
export interface OfficialRendererProvenanceInput {
  outputDir: string;
  fixture: RenderFixture;
  stages: MermaidSvgStages;
  themeName: string;
  themeVariables: MermaidThemeVariables;
  mermaidConfig: MermaidConfig;
  normalizationRequest: NormalizationRequest;
  mermaidJs: string;
  mermaidZenumlJs: string;
  runtimeScripts: string[];
  configSourceFiles: string[];
  referenceMode: OfficialReferenceMode;
  referenceScope: "formal" | "diagnostic";
}
export interface FileProvenance {
  path: string;
  sha256: string;
  bytes: number;
  declaredVersion: string | null;
}
export const Stage = {
  raw: "raw-mermaid.svg",
  restored: "i18n-restored.svg",
  normalized: "normalized.svg",
} as const;
export type OfficialRendererPrimaryStage = "rawMermaid" | "normalized";
export function primaryStageForDiagramType(diagramType: string): OfficialRendererPrimaryStage {
  return diagramType.toLowerCase() === "classdiagram" ? "rawMermaid" : "normalized";
}
export function primaryStageForReferenceMode(
  mode: OfficialReferenceMode,
  diagramType: string,
): OfficialRendererPrimaryStage {
  return mode === "strictVendorOriginal" ? "rawMermaid" : primaryStageForDiagramType(diagramType);
}
export function primarySvgForStages(stages: MermaidSvgStages): string {
  return primaryStageForDiagramType(stages.diagramType) === "rawMermaid"
    ? stages.rawSvg
    : stages.normalizedSvg;
}

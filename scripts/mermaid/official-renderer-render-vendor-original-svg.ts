import type { DiagramTheme } from "./diagram_theme";
import type { MermaidNormalizationRequest, RenderFixture } from "./official-renderer-options";
import type {
  MermaidConfig,
  MermaidI18nWindow,
  MermaidSvgStages,
  PageHandle,
} from "./official-renderer-types";
export function renderVendorOriginalSvg(
  ctxTheme: DiagramTheme,
  page: PageHandle,
  fixture: RenderFixture,
): Promise<MermaidSvgStages> {
  const source = fixture.originalFenceSource;
  if (source === undefined) throw new Error(`Missing original fence bytes: ${fixture.slug}`);
  const canonicalSource = fixture.canonicalSource;
  if (canonicalSource === undefined) throw new Error(`Missing canonical source: ${fixture.slug}`);
  return page.evaluate(
    async ({ config, input }) => {
      const runtime = window as MermaidI18nWindow;
      const mermaid = runtime.mermaid;
      if (mermaid === undefined) throw new Error("Vendor Mermaid runtime was not registered");
      const zenuml = runtime["mermaid-zenuml"];
      if (zenuml === undefined) throw new Error("Vendor ZenUML runtime was not registered");
      mermaid.initialize(config);
      await mermaid.registerExternalDiagrams([zenuml]);
      const result = await mermaid.render(`official-${input.slug}`, input.source);
      const diagramType =
        result.diagramType.toLowerCase() === "class" ? "classDiagram" : result.diagramType;
      return {
        diagramType,
        rawSvg: result.svg,
        restoredSvg: result.svg,
        normalizedSvg: result.svg,
        originalSource: input.source,
        preprocessedSource: input.source,
        renderSource: input.source,
        replacements: [],
        mermaidVersion: mermaid.version ?? null,
      };
    },
    { config: mermaidConfig(ctxTheme), input: { slug: fixture.slug, source: canonicalSource } },
  );
}
export function normalizationRequest(ctxTheme: DiagramTheme): MermaidNormalizationRequest {
  return {
    theme: ctxTheme.mermaidTheme,
    text: ctxTheme.text,
    fill: ctxTheme.getFill(),
    stroke: ctxTheme.getStroke(),
    arrow: ctxTheme.getArrow(),
    background: "transparent",
    source: "",
  };
}
export function mermaidConfig(ctxTheme: DiagramTheme): MermaidConfig {
  return {
    startOnLoad: false,
    securityLevel: "loose",
    htmlLabels: false,
    theme: ctxTheme.mermaidTheme,
    flowchart: { htmlLabels: false, useMaxWidth: false },
    sequence: { useMaxWidth: false },
    themeVariables: ctxTheme.variables(),
  };
}

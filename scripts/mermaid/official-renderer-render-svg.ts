import { validateGeneratedClassReference } from "./class-reference-gate";
import type { DiagramTheme } from "./diagram_theme";
import { assertStrictOriginal } from "./official-reference-mode";
import {
  isStrictMode,
  type RendererOptions,
  type RenderFixture,
} from "./official-renderer-options";
import { primaryStageForDiagramType } from "./official-renderer-provenance";
import {
  mermaidConfig,
  normalizationRequest,
  renderVendorOriginalSvg,
} from "./official-renderer-render-vendor-original-svg";
import type { MermaidI18nWindow, MermaidSvgStages, PageHandle } from "./official-renderer-types";
import { OfficialSourceNormalizer } from "./official-source-normalizer";
export function renderSvg(
  ctxOptions: RendererOptions,
  ctxTheme: DiagramTheme,
  page: PageHandle,
  fixture: RenderFixture,
): Promise<MermaidSvgStages> {
  if (ctxOptions.referenceMode === "strictVendorOriginal") {
    return renderVendorOriginalSvg(ctxTheme, page, fixture);
  }
  const input = {
    ...fixture,
    originalSource: fixture.source,
    source: OfficialSourceNormalizer.normalize(fixture.source),
  };
  return page.evaluate(
    async ({ config, input, request }) => {
      const i18nWindow = window as MermaidI18nWindow;
      const requireMermaid = (runtime: MermaidI18nWindow) => {
        if (runtime.mermaid === undefined) {
          throw new Error("Mermaid runtime was not registered");
        }
        return runtime.mermaid;
      };
      const requireDiagramType = (runtime: MermaidI18nWindow) => {
        if (runtime.katanaMermaidDiagramType === undefined) {
          throw new Error("Mermaid diagram-type helper was not registered");
        }
        return runtime.katanaMermaidDiagramType;
      };
      const requireNormalizer = (runtime: MermaidI18nWindow) => {
        if (runtime.katanaNormalizeMermaidSourceI18n === undefined) {
          throw new Error("Mermaid i18n normalizer was not registered");
        }
        return runtime.katanaNormalizeMermaidSourceI18n;
      };
      const requireRestore = (runtime: MermaidI18nWindow) => {
        if (runtime.katanaRestoreMermaidI18nText === undefined) {
          throw new Error("Mermaid i18n restore helper was not registered");
        }
        return runtime.katanaRestoreMermaidI18nText;
      };
      const requireSvgNormalizer = (runtime: MermaidI18nWindow) => {
        if (runtime.katanaNormalizeMermaidSvg === undefined) {
          throw new Error("Mermaid SVG normalizer was not registered");
        }
        return runtime.katanaNormalizeMermaidSvg;
      };
      const normalized = requireNormalizer(i18nWindow)(input.source);
      const mermaidValue = requireMermaid(i18nWindow);
      mermaidValue.initialize(config);
      if (requireDiagramType(i18nWindow)(normalized.source) === "zenuml") {
        if (i18nWindow.__katanaMermaidZenuml === undefined) {
          throw new Error("ZenUML runtime asset was not registered");
        }
        await mermaidValue.registerExternalDiagrams([i18nWindow.__katanaMermaidZenuml]);
      }
      const diagramType = requireDiagramType(i18nWindow)(normalized.source);
      return mermaidValue.render(`official-${input.slug}`, normalized.source).then((result) => {
        const restored = requireRestore(i18nWindow)(result.svg, normalized.replacements);
        const normalizedSvg = requireSvgNormalizer(i18nWindow)(restored, {
          ...request,
          source: normalized.source,
        });
        if (diagramType === "classdiagram" && normalized.source !== input.source) {
          throw new Error("classDiagram source normalization changed the render input");
        }
        return {
          diagramType,
          rawSvg: result.svg,
          restoredSvg: restored,
          normalizedSvg,
          originalSource: input.originalSource,
          preprocessedSource: input.source,
          renderSource: normalized.source,
          replacements: normalized.replacements,
          mermaidVersion: mermaidValue.version ?? null,
        };
      });
    },
    {
      config: mermaidConfig(ctxTheme),
      input,
      request: normalizationRequest(ctxTheme),
    },
  );
}
export function validateRenderedStages(
  ctxOptions: RendererOptions,
  fixture: RenderFixture,
  stages: MermaidSvgStages,
) {
  const strict = isStrictMode(ctxOptions);
  if (strict) assertStrictOriginal(fixture.canonicalSource ?? "", stages);
  const primaryStage = primaryStageForDiagramType(stages.diagramType);
  const isClassDiagram = strict
    ? matchesClassDiagram(stages.diagramType)
    : primaryStage === "rawMermaid";
  const source = strict ? (fixture.canonicalSource ?? "") : fixture.source;
  if (isClassDiagram && (stages.preprocessedSource !== source || stages.renderSource !== source)) {
    throw new Error("classDiagram render source must exactly match the fixture source");
  }
  validateGeneratedClassReference({
    slug: fixture.slug,
    diagramType: isClassDiagram ? "classDiagram" : stages.diagramType,
    source,
    renderSource: stages.renderSource,
    rawSvg: stages.rawSvg,
    restoredSvg: stages.restoredSvg,
  });
}
export function matchesClassDiagram(diagramType: string): boolean {
  return diagramType.toLowerCase().startsWith("class");
}

import type {
  OfficialRendererProvenanceInput,
  RenderFixture,
} from "./official-renderer-provenance-input";
import type { MermaidSvgStages } from "./official-renderer-types";
export function validateOfficialRendererStageIntegrity(
  fixture: RenderFixture,
  stages: MermaidSvgStages,
) {
  if (fixture.slug.trim() === "" || fixture.source.trim() === "") {
    throw new Error("Official renderer provenance requires a fixture slug and source");
  }
  if (stages.originalSource !== fixture.source) {
    throw new Error(
      "Official renderer provenance fixture source does not match the rendered source",
    );
  }
  if (fixture.canonicalSource !== undefined && stages.originalSource !== fixture.canonicalSource) {
    throw new Error("Official renderer canonical source does not match the rendered source");
  }
  if (stages.diagramType.trim() === "") {
    throw new Error("Official renderer provenance requires a recognized diagram type");
  }
  if (
    stages.diagramType.toLowerCase() === "classdiagram" &&
    (stages.preprocessedSource !== fixture.source || stages.renderSource !== fixture.source)
  ) {
    throw new Error("classDiagram provenance requires the original fixture source as render input");
  }
  if (stages.diagramType.toLowerCase() === "classdiagram" && stages.rawSvg !== stages.restoredSvg) {
    throw new Error("classDiagram raw and i18n-restored SVG stages must be byte-identical");
  }
  validateSvgStage("raw Mermaid", stages.rawSvg);
  validateSvgStage("restored", stages.restoredSvg);
  validateSvgStage("normalized", stages.normalizedSvg);
}
export function validateInput(input: OfficialRendererProvenanceInput) {
  validateOfficialRendererStageIntegrity(input.fixture, input.stages);
  if (input.referenceMode === "strictVendorOriginal") {
    const canonicalSource = input.fixture.canonicalSource ?? input.fixture.source;
    if (
      input.stages.originalSource !== canonicalSource ||
      input.stages.preprocessedSource !== canonicalSource ||
      input.stages.renderSource !== canonicalSource ||
      input.stages.replacements.length !== 0 ||
      input.stages.rawSvg !== input.stages.restoredSvg ||
      input.stages.rawSvg !== input.stages.normalizedSvg ||
      input.runtimeScripts.length !== 0
    ) {
      throw new Error(
        "strictVendorOriginal provenance requires unchanged source and raw SVG stages",
      );
    }
  }
}
function validateSvgStage(name: string, svg: string) {
  const trimmed = svg.trimStart();
  if (!/<svg(?:\s|>)/i.test(trimmed) || !/<\/svg\s*>\s*$/i.test(svg)) {
    throw new Error(`Official renderer ${name} stage is not a complete SVG document`);
  }
}

import { readFileSync } from "node:fs";
import { createContext, runInContext } from "node:vm";
export const RUNTIME_DIRECTORY = new URL(
  "../../crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/",
  import.meta.url,
);
export function measurePlainText(diagramType: string, text: string) {
  const context = createContext({
    KatanaNode: class {},
    __katanaMermaidDiagramType: diagramType,
    textInput: text,
  });
  for (const name of [
    "dom_text_metrics.js",
    "dom_text_measure.js",
    "dom_text_measure_c4.js",
    "dom_text_measure_unicode.js",
    "dom_canvas_context.js",
    "dom_canvas_metrics.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  return {
    value: runInContext("katanaMeasuredTextValue(textInput)", context) as string,
    domWidth: runInContext("katanaTextWidth(textInput)", context) as number,
    canvasWidth: runInContext('katanaCanvasTextWidth(textInput, "16px Arial")', context) as number,
  };
}
export type SvgShapeCase = {
  tag: "circle" | "ellipse" | "rect";
  attributes: Record<string, string>;
  expected: { x: number; y: number; width: number; height: number };
};
export function measureSvgShapes(cases: SvgShapeCase[]) {
  const context = createContext({ KatanaNode: class {}, shapeCases: cases });
  for (const name of [
    "svg_transform_bounds.js",
    "dom_layout.js",
    "dom_layout_text.js",
    "dom_measure.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  return runInContext(
    `shapeCases.map(({ tag, attributes }) => {
      const node = {
        localName: tag,
        getAttribute: (name) => attributes[name] ?? null,
        children: [],
      };
      return {
        visible: katanaVisibleMeasuredBox(node),
        accurate: katanaVisibleMeasuredBoxAccurate(node),
      };
    })`,
    context,
  ) as Array<{
    visible: { x: number; y: number; width: number; height: number };
    accurate: { x: number; y: number; width: number; height: number };
  }>;
}

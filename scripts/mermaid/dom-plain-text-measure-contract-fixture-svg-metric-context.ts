import { readFileSync } from "node:fs";
import { createContext, runInContext } from "node:vm";
import { RUNTIME_DIRECTORY } from "./dom-plain-text-measure-contract-fixture-svg-shapes";
export type SvgMetricCell = { x: number; y: number; width: number; height: number };
type SvgMetrics = {
  advance: number;
  ascent: number;
  descent: number;
  layoutAscent?: number | null | undefined;
  inkLeft?: number;
  inkTop?: number;
  inkRight?: number;
  inkBottom?: number;
};
export function measureNativeSvgMetricCell(
  metrics: SvgMetrics,
  dominantBaseline = "auto",
  xHeight?: number,
): SvgMetricCell {
  const { context } = svgMetricContext(metrics, dominantBaseline, xHeight);
  for (const name of [
    "dom_css_style.js",
    "dom_css_style_variables.js",
    "dom_text_metrics.js",
    "dom_text_font_context.js",
    "dom_text_font_context_relative_weights.js",
    "svg_transform_bounds.js",
    "dom_layout.js",
    "dom_layout_text.js",
    "dom_text_measure.js",
    "dom_text_measure_c4.js",
    "dom_text_measure_unicode.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  const box = runInContext(
    'katanaAnchoredTextNodeBox(metricNode, "x", 10, 20)',
    context,
  ) as SvgMetricCell;
  return { x: box.x, y: box.y, width: box.width, height: box.height };
}
export function measureSvgFallbackMetricCell(
  metrics: SvgMetrics,
  dominantBaseline: string,
  xHeight: number,
  positioned: boolean,
): { box: SvgMetricCell; nativeMetricCalls: number } {
  const { context, nativeMetricCalls } = svgMetricContext(
    metrics,
    dominantBaseline,
    xHeight,
    false,
  );
  for (const name of [
    "dom_css_style.js",
    "dom_css_style_variables.js",
    "dom_text_metrics.js",
    "dom_text_font_context.js",
    "dom_text_font_context_relative_weights.js",
    "svg_transform_bounds.js",
    "dom_layout.js",
    "dom_layout_text.js",
    "dom_text_measure.js",
    "dom_text_measure_c4.js",
    "dom_text_measure_unicode.js",
    "dom_text_fragment_layout.js",
    "dom_text_run_lines.js",
    "dom_text_run_lines_direction.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  const expression = positioned
    ? `(() => {
        const font = katanaResolvedNodeTextFont(metricNode);
        return katanaPositionedTextRunBox({ node: metricNode, font, x: 10, y: 20, width: 10 }, 0);
      })()`
    : 'katanaAnchoredTextNodeBox(metricNode, "x", 10, 20)';
  const box = runInContext(expression, context) as SvgMetricCell;
  return {
    box: { x: box.x, y: box.y, width: box.width, height: box.height },
    nativeMetricCalls: nativeMetricCalls.length,
  };
}
function svgMetricContext(
  metrics: SvgMetrics,
  dominantBaseline: string,
  xHeight?: number,
  nativeAdvanceEligible = true,
) {
  const nativeMetricCalls: number[] = [];
  const context = createContext({
    KatanaNode: class {},
    KATANA_HTML_NAMESPACE: "http://www.w3.org/1999/xhtml",
    __katanaMermaidDiagramType: "flowchart",
    __katanaMeasureSvgTextMetrics: () => {
      nativeMetricCalls.push(1);
      return metrics;
    },
    __katanaMeasureSvgFontXHeight: () => xHeight,
    parentNode: {
      nodeType: 1,
      parentNode: null,
      style: {
        getPropertyValue: (name: string) => {
          if (name === "dominant-baseline") return dominantBaseline;
          if (name === "letter-spacing" && !nativeAdvanceEligible) return "1px";
          return "";
        },
        getPropertyPriority: () => "",
      },
      getAttribute: () => null,
    },
    metricNode: {
      namespaceURI: "http://www.w3.org/2000/svg",
      nodeType: 1,
      localName: "text",
      parentNode: null as object | null,
      children: [],
      style: { getPropertyValue: () => "", getPropertyPriority: () => "" },
      getAttribute: () => "",
    },
  });
  runInContext("metricNode.parentNode = parentNode", context);
  return { context, nativeMetricCalls };
}
export function mockFontStyle(values: Record<string, string>) {
  return {
    getPropertyValue: (name: string) => values[name] ?? "",
    getPropertyPriority: () => "",
  };
}

import { expect } from "bun:test";
import { readFileSync } from "node:fs";
import { createContext, runInContext } from "node:vm";
import {
  mockFontStyle,
  type SvgMetricCell,
} from "./dom-plain-text-measure-contract-fixture-svg-metric-context";
import { RUNTIME_DIRECTORY } from "./dom-plain-text-measure-contract-fixture-svg-shapes";

function svgExContext(
  size: string,
  xHeight: number | undefined,
  calls: unknown[][],
  inheritedSize = "16px",
) {
  const root = {
    nodeType: 1,
    parentNode: null as object | null,
    style: mockFontStyle({ "font-family": "Noto Sans", "font-size": inheritedSize }),
    getAttribute: () => null,
  };
  const node = {
    nodeType: 1,
    parentNode: root,
    style: mockFontStyle({ "font-size": size }),
    getAttribute: () => null,
  };
  return createContext({
    KatanaNode: class {},
    KATANA_HTML_NAMESPACE: "http://www.w3.org/1999/xhtml",
    metricNode: node,
    katanaCssText: () => "",
    katanaCascadedStyleValue: (target: typeof root, name: string) =>
      target.style.getPropertyValue(name),
    katanaResolvedTextFamilyValue: (_target: typeof root, value: string) => value,
    katanaMermaidNativeAdvanceRuntime: () => true,
    __katanaMeasureSvgFontXHeight: (
      family: string,
      fontSize: number,
      weight: number,
      italic: boolean,
    ) => {
      calls.push([family, fontSize, weight, italic]);
      return xHeight;
    },
  });
}
export function resolveSvgExSize(size: string, xHeight: number | undefined) {
  const calls: unknown[][] = [];
  const context = svgExContext(size, xHeight, calls);
  for (const name of [
    "dom_text_font_context.js",
    "dom_text_font_context_relative_weights.js",
    "dom_text_measure.js",
    "dom_text_measure_c4.js",
    "dom_text_measure_unicode.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  const result = runInContext(
    `({fontSize: katanaResolvedNodeTextFont(metricNode).size,
      lineHeightSize: katanaInheritedFontSize(metricNode)})`,
    context,
  ) as { fontSize: number; lineHeightSize: number };
  return { ...result, calls };
}
export function resolveLegacySvgFontSize(size: string, inheritedSize: string) {
  const context = svgExContext(size, 7.5, [], inheritedSize);
  for (const name of [
    "dom_text_font_context.js",
    "dom_text_font_context_relative_weights.js",
    "dom_text_measure.js",
    "dom_text_measure_c4.js",
    "dom_text_measure_unicode.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  return runInContext("katanaInheritedFontSize(metricNode)", context) as number;
}
export function assertMiddleBaselineShift(
  actual: SvgMetricCell,
  baseline: SvgMetricCell,
  offset: number,
) {
  expect(actual.y).toBeCloseTo(baseline.y + offset, 10);
}
export function nativeRuntimeGate(source: string | null, drawio: boolean): boolean {
  const context = createContext({ KatanaNode: class {}, sourceInput: source });
  for (const name of [
    "mermaid_diagram_type.js",
    "dom_text_measure.js",
    "dom_text_measure_c4.js",
    "dom_text_measure_unicode.js",
  ]) {
    runInContext(readFileSync(new URL(name, RUNTIME_DIRECTORY), "utf8"), context);
  }
  if (source !== null) {
    runInContext(
      "globalThis.__katanaMermaidDiagramType = katanaMermaidDiagramType(sourceInput)",
      context,
    );
  }
  if (drawio) {
    runInContext("globalThis.__katanaDrawioRequest = { source: '<mxfile/>' }", context);
  }
  return runInContext("katanaMermaidNativeAdvanceRuntime()", context) as boolean;
}
const MIXED_C4_RUN_SCRIPT = `(() => {
  const ns = "http://www.w3.org/2000/svg";
  const group = document.createElementNS(ns, "g");
  group.style.setProperty("font-weight", "bold");
  const outer = document.createElementNS(ns, "tspan");
  outer.style.setProperty("font-family", "Open Sans, sans-serif");
  outer.style.setProperty("font-size", "14px");
  for (const [weight, text] of [["normal", "Banking System"], ["bold", " F Queue"]]) {
    const inner = document.createElementNS(ns, "tspan");
    inner.setAttribute("font-weight", weight);
    inner.textContent = text;
    outer.appendChild(inner);
  }
  group.appendChild(outer);
  const normal = document.createElementNS(ns, "tspan");
  normal.style.setProperty("font-family", "Open Sans, sans-serif");
  normal.style.setProperty("font-size", "14px");
  normal.setAttribute("font-weight", "normal");
  normal.textContent = "Banking System F Queue";
  return {
    mixed: outer.getComputedTextLength(),
    sum: outer.children[0].getComputedTextLength() + outer.children[1].getComputedTextLength(),
    flattenedNormal: normal.getComputedTextLength(),
    nativeInstalled: typeof globalThis.__katanaMeasureText === "function",
  };
})()`;
export function mixedC4RunWidths() {
  const context = createContext({ sourceInput: "C4Dynamic\n title Mixed runs" });
  runInContext(
    readFileSync(new URL("mermaid_diagram_type.js", RUNTIME_DIRECTORY), "utf8"),
    context,
  );
  runInContext(
    "globalThis.__katanaMermaidDiagramType = katanaMermaidDiagramType(sourceInput)",
    context,
  );
  const bundle = new URL(
    "../../crates/katana-render-runtime/src/markdown/diagram_runtime/generated/mermaid-runtime.min.js",
    import.meta.url,
  );
  runInContext(readFileSync(bundle, "utf8"), context);
  return runInContext(MIXED_C4_RUN_SCRIPT, context) as {
    mixed: number;
    sum: number;
    flattenedNormal: number;
    nativeInstalled: boolean;
  };
}

import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { createContext, runInContext } from "node:vm";
import {
  mixedC4RunWidths,
  nativeRuntimeGate,
} from "./dom-plain-text-measure-contract-fixture-svg-ex-context";
import { measureNativeSvgMetricCell } from "./dom-plain-text-measure-contract-fixture-svg-metric-context";
import { RUNTIME_DIRECTORY } from "./dom-plain-text-measure-contract-fixture-svg-shapes";
export function registerDrawioHtmlLabelMeasurement(): void {
  test.each([
    ["NaN", Number.NaN],
    ["infinity", Number.POSITIVE_INFINITY],
    ["negative", -1],
    ["null", null],
    ["explicit undefined", undefined],
  ] as const)("invalid optional layout ascent is rejected: %s", (_label, layoutAscent) => {
    expect(() =>
      measureNativeSvgMetricCell({ advance: 20, ascent: 11, descent: 3, layoutAscent }),
    ).toThrow("native SVG font metrics are invalid");
  });
  test("native SVG advance follows existing Mermaid type and excludes Drawio and ZenUML requests", () => {
    expect(nativeRuntimeGate(null, false)).toBeFalse();
    expect(nativeRuntimeGate("flowchart LR\n a-->b", false)).toBeTrue();
    expect(nativeRuntimeGate("classDiagram\n class A", false)).toBeTrue();
    expect(nativeRuntimeGate("C4Dynamic\n title Scope", false)).toBeTrue();
    expect(nativeRuntimeGate("zenuml\n A->B", false)).toBeFalse();
    expect(nativeRuntimeGate(null, true)).toBeFalse();
    expect(nativeRuntimeGate("flowchart LR\n a-->b", true)).toBeFalse();
  });
  test("Drawio plain HTML label measurement preserves direct div rows", () => {
    const context = createContext({
      __katanaDrawioRequest: {},
      label: {
        localName: "div",
        _textContent: "External",
        children: [
          {
            localName: "div",
            _textContent: "",
            children: [{ localName: "#text", _textContent: "Users", children: [] }],
          },
          { localName: "br", _textContent: "", children: [] },
          { localName: "#text", _textContent: "Access", children: [] },
        ],
      },
    });
    runInContext(
      readFileSync(new URL("dom_drawio_label_measure.js", RUNTIME_DIRECTORY), "utf8"),
      context,
    );
    expect(runInContext("katanaDrawioLabelLines(label)", context)).toEqual([
      "External",
      "Users",
      "",
      "Access",
    ]);
  });
  test("C4 nested tspan respects nearest normal and bold runs through public DOM measurement", () => {
    const widths = mixedC4RunWidths();
    expect(widths.nativeInstalled).toBeFalse();
    expect(widths.mixed).toBeCloseTo(widths.sum, 10);
    expect(widths.mixed).toBeGreaterThan(widths.flattenedNormal);
  });
}

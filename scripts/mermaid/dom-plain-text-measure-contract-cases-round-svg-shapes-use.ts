import { expect, test } from "bun:test";
import {
  assertMiddleBaselineShift,
  resolveLegacySvgFontSize,
  resolveSvgExSize,
} from "./dom-plain-text-measure-contract-fixture-svg-ex-context";
import {
  measureNativeSvgMetricCell,
  measureSvgFallbackMetricCell,
} from "./dom-plain-text-measure-contract-fixture-svg-metric-context";
import {
  measurePlainText,
  measureSvgShapes,
  type SvgShapeCase,
} from "./dom-plain-text-measure-contract-fixture-svg-shapes";
export function registerRoundSvgShapesUse(): void {
  test("round SVG shapes use cx/cy/radii before unrelated explicit box attributes", () => {
    const cases: SvgShapeCase[] = [
      {
        tag: "circle",
        attributes: { x: "100", y: "200", width: "14", height: "14", cx: "20", cy: "30", r: "7" },
        expected: { x: 13, y: 23, width: 14, height: 14 },
      },
      {
        tag: "ellipse",
        attributes: {
          x: "100",
          y: "200",
          width: "16",
          height: "10",
          cx: "20",
          cy: "30",
          rx: "8",
          ry: "5",
        },
        expected: { x: 12, y: 25, width: 16, height: 10 },
      },
      {
        tag: "rect",
        attributes: { x: "100", y: "200", width: "16", height: "10" },
        expected: { x: 100, y: 200, width: 16, height: 10 },
      },
    ];
    for (const [index, result] of measureSvgShapes(cases).entries()) {
      const current = cases[index];
      if (!current) throw new Error(`missing SVG shape case at index ${index}`);
      const expected = current.expected;
      expect(result.visible).toMatchObject(expected);
      expect(result.accurate).toMatchObject(expected);
    }
  });
  test("DOM and Canvas measure entity-looking plain text literally for every diagram", () => {
    for (const diagram of ["block", "classDiagram", "c4Dynamic", "flowchart", "treemap"]) {
      const nbsp = measurePlainText(diagram, "\u00A0");
      for (const literal of ["&nbsp;", "&amp;nbsp;", "&#160;", "&#xA0;"]) {
        const measured = measurePlainText(diagram, literal);
        expect(measured.value).toBe(literal);
        expect(measured.domWidth).toBeGreaterThan(nbsp.domWidth);
        expect(measured.canvasWidth).toBeGreaterThan(nbsp.canvasWidth);
      }
    }
  });
  test("already decoded NBSP has the same advance as a space without changing its text", () => {
    for (const diagram of ["block", "classDiagram", "c4Dynamic", "flowchart", "treemap"]) {
      const nbsp = measurePlainText(diagram, "\u00A0");
      const space = measurePlainText(diagram, " ");
      expect(nbsp.value).toBe("\u00A0");
      expect(nbsp.domWidth).toBe(space.domWidth);
      expect(nbsp.canvasWidth).toBe(space.canvasWidth);
    }
  });
  test("optional layout ascent changes the SVG cell top without replacing ink bounds", () => {
    const metrics = {
      advance: 20,
      ascent: 11.3,
      descent: 3.2,
      inkLeft: -2,
      inkTop: -8,
      inkRight: 22,
      inkBottom: 4,
    };
    const natural = measureNativeSvgMetricCell(metrics);
    const adjusted = measureNativeSvgMetricCell({ ...metrics, layoutAscent: 15 });
    const zero = measureNativeSvgMetricCell({ ...metrics, layoutAscent: 0 });
    const overhang = measureNativeSvgMetricCell({ ...metrics, layoutAscent: 15, inkTop: -20 });

    expect(natural).toEqual({ x: 8, y: 9, width: 24, height: 15 });
    expect(adjusted).toEqual({ x: 8, y: 5, width: 24, height: 19 });
    expect(zero).toEqual({ x: 8, y: 12, width: 24, height: 12 });
    expect(overhang).toEqual({ x: 8, y: 0, width: 24, height: 24 });
  });
  test("dominant baseline middle shifts native SVG metrics by half the selected font x-height", () => {
    const metrics = { advance: 10, ascent: 8, descent: 2 };
    const baseline = measureNativeSvgMetricCell(metrics, "alphabetic");
    const middle = measureNativeSvgMetricCell(metrics, "middle", 7.3125);
    const missingMetric = measureNativeSvgMetricCell(metrics, "middle");
    const unsupported = measureNativeSvgMetricCell(metrics, "central", 7.3125);

    expect(middle.y).toBeCloseTo(baseline.y + 7.3125 / 2, 10);
    expect(missingMetric.y).toBeCloseTo(baseline.y + 16 * 0.25, 10);
    expect(unsupported.y).toBe(baseline.y);
  });
  test("middle baseline offset is preserved in SVG metric and positioned-run fallbacks", () => {
    const metrics = { advance: 10, ascent: 8, descent: 2 };
    for (const positioned of [false, true]) {
      const baseline = measureSvgFallbackMetricCell(metrics, "alphabetic", 7.3125, positioned);
      const middle = measureSvgFallbackMetricCell(metrics, "middle", 7.3125, positioned);

      expect(baseline.nativeMetricCalls).toBe(0);
      expect(middle.nativeMetricCalls).toBe(0);
      assertMiddleBaselineShift(middle.box, baseline.box, 7.3125 / 2);
    }
  });
  test("SVG ex size uses inherited font x-height in both layout paths", () => {
    const resolved = resolveSvgExSize("4ex", 7.5);
    expect(resolved.fontSize).toBe(30);
    expect(resolved.lineHeightSize).toBe(30);
    expect(resolved.calls).toEqual([
      ["Noto Sans", 16, 400, false],
      ["Noto Sans", 16, 400, false],
    ]);
  });
  test("SVG ex uses the CSS fallback only when the selected font has no x-height", () => {
    const resolved = resolveSvgExSize("4ex", undefined);
    expect(resolved.fontSize).toBe(32);
    expect(resolved.lineHeightSize).toBe(32);
  });
  test("legacy line-height size keeps negative values and cascades invalid values", () => {
    expect(resolveLegacySvgFontSize("-2em", "16px")).toBe(-32);
    expect(resolveLegacySvgFontSize("invalid", "20px")).toBe(20);
    expect(resolveLegacySvgFontSize("initial", "20px")).toBe(20);
  });
}

import { expect, test } from "bun:test";
import {
  measure,
  measureAccurate,
  node,
} from "./dom-svg-bbox-visibility-contract-fixture-measurement-context";
export function registerDisplayNoneGroupsRetain(): void {
  test("SVG child boxes omit authored display:none subtrees but retain visibility:hidden geometry", () => {
    const hiddenShape = node("rect", {
      attributes: {
        "style:display": "none",
        x: "10",
        y: "20",
        width: "7",
        height: "9",
      },
      box: { x: 10, y: 20, width: 7, height: 9 },
    });
    const retainedShape = node("rect", {
      attributes: { visibility: "hidden", x: "30", y: "40", width: "5", height: "6" },
      box: { x: 30, y: 40, width: 5, height: 6 },
    });
    const presentationHidden = node("rect", {
      attributes: { display: "none", x: "50", y: "60", width: "8", height: "9" },
      box: { x: 50, y: 60, width: 8, height: 9 },
    });
    const source = node("svg", { children: [hiddenShape, retainedShape, presentationHidden] });
    const result = measure(source, source);

    expect(result.childBoxes).toEqual([{ x: 30, y: 40, width: 5, height: 6 }]);
    expect(result.measured).toEqual({ x: 30, y: 40, width: 5, height: 6 });
    expect(measure(source, hiddenShape).measured).toEqual({ x: 10, y: 20, width: 7, height: 9 });
  });
  test("display:none SVG groups retain intrinsic boxes while hidden self geometry is zero", () => {
    const hiddenGroup = node("g", {
      attributes: { "style:display": "none" },
      children: [
        node("rect", { box: { x: 10, y: 20, width: 100, height: 50 } }),
        node("text", { box: { x: 20, y: 26, width: 32.90625, height: 18 } }),
      ],
    });
    const hiddenSelfNodes = [
      node("rect", {
        attributes: { "style:display": "none" },
        box: { x: 30, y: 40, width: 80, height: 60 },
      }),
      node("text", {
        attributes: { "style:display": "none" },
        box: { x: 20, y: 26, width: 32.90625, height: 18 },
      }),
      node("tspan", {
        attributes: { "style:display": "none" },
        box: { x: 20, y: 26, width: 32.90625, height: 18 },
      }),
      node("a", {
        attributes: { "style:display": "none" },
        children: [node("rect", { box: { x: 10, y: 20, width: 100, height: 50 } })],
      }),
      node("switch", {
        attributes: { "style:display": "none" },
        children: [node("rect", { box: { x: 10, y: 20, width: 100, height: 50 } })],
      }),
      node("svg", {
        attributes: { "style:display": "none" },
        children: [node("rect", { box: { x: 10, y: 20, width: 100, height: 50 } })],
      }),
    ];
    const source = node("svg", { children: [hiddenGroup, ...hiddenSelfNodes] });

    expect(measureAccurate(source, hiddenGroup)).toEqual({
      x: 10,
      y: 20,
      width: 100,
      height: 50,
    });
    for (const hiddenSelfNode of hiddenSelfNodes) {
      expect(measureAccurate(source, hiddenSelfNode)).toEqual({
        x: 0,
        y: 0,
        width: 0,
        height: 0,
      });
    }
    expect(measure(source, source).childBoxes).toEqual([]);
  });
  test("SVG child unions omit empty text points and retain painted text and degenerate geometry", () => {
    const degenerateGroup = (
      tag: string,
      x: number,
      attributes: Record<string, string> = {},
      textContent = "",
    ) =>
      node("g", {
        attributes: { transform: `translate(${x} 70)` },
        box: { x: 0, y: 0, width: 0, height: 0 },
        children: [node(tag, { attributes, textContent })],
      });
    const pointChildren = [
      degenerateGroup("text", 10),
      node("g", {
        attributes: { transform: "translate(15 70)" },
        children: [node("text", { children: [node("tspan")] })],
      }),
      degenerateGroup("text", 20, {}, "visible"),
      node("line", { attributes: { transform: "translate(30 70)" } }),
      node("path", { attributes: { d: "M0 0", transform: "translate(40 70)" } }),
      node("rect", { attributes: { transform: "translate(50 70)" } }),
      node("g", { attributes: { transform: "translate(60 70)" } }),
      degenerateGroup("text", 80, { "style:display": "none" }, "hidden"),
    ];
    const source = node("svg", { children: pointChildren });
    const result = measure(source, source);

    expect(result.childBoxes).toEqual([
      { x: 20, y: 70, width: 0, height: 0 },
      { x: 30, y: 70, width: 0, height: 0 },
      { x: 40, y: 70, width: 0, height: 0 },
    ]);
    expect(result.measured).toEqual({ x: 20, y: 70, width: 20, height: 0 });
  });
}

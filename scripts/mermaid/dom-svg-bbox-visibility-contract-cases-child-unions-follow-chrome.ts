import { expect, test } from "bun:test";
import { measure, node } from "./dom-svg-bbox-visibility-contract-fixture-measurement-context";
export function registerChildUnionsFollowChrome(): void {
  test("SVG child unions follow Chrome positioned empty text container depth", () => {
    const positionedEmptyText = () =>
      node("text", {
        attributes: { y: "-10.1" },
        children: [node("tspan", { attributes: { x: "0", y: "-0.1em", dy: "1.1em" } })],
      });
    const directText = positionedEmptyText();
    const oneContainer = node("g", {
      attributes: { transform: "translate(82.765625 -9.5)" },
      children: [positionedEmptyText()],
    });
    const twoContainers = node("g", {
      attributes: { transform: "translate(120 0)" },
      children: [node("g", { children: [positionedEmptyText()] })],
    });
    const threeContainers = node("g", {
      attributes: { transform: "translate(150 0)" },
      children: [node("g", { children: [node("g", { children: [positionedEmptyText()] })] })],
    });
    const hiddenPositionedEmptyLabel = node("g", {
      attributes: { "style:display": "none", transform: "translate(180 0)" },
      children: [positionedEmptyText()],
    });
    const source = node("svg", {
      children: [
        directText,
        oneContainer,
        twoContainers,
        threeContainers,
        hiddenPositionedEmptyLabel,
      ],
    });

    expect(measure(source, source)).toEqual({
      childBoxes: [
        { x: 0, y: 0, width: 0, height: 0 },
        { x: 82.765625, y: -9.5, width: 0, height: 0 },
      ],
      measured: { x: 0, y: -9.5, width: 82.765625, height: 9.5 },
    });
  });
  test("parent text fallback excludes display:none child labels", () => {
    const visibleOnly = node("g", { children: [node("text", { textContent: "x" })] });
    const withHiddenChild = node("g", {
      children: [
        node("g", {
          attributes: { "style:display": "none" },
          children: [node("text", { textContent: "hidden label expands the fallback" })],
        }),
        node("text", { textContent: "x" }),
      ],
    });

    expect(measure(withHiddenChild, withHiddenChild)).toEqual(measure(visibleOnly, visibleOnly));
  });
  test("hidden treemap text does not expand its visible section box", () => {
    const section = node("g", {
      children: [
        node("rect", {
          attributes: { width: "1000", height: "400" },
          box: { x: 0, y: 0, width: 1000, height: 400 },
        }),
        node("text", {
          attributes: { "style:display": "none" },
          box: { x: 1000, y: 0, width: 20, height: 47.5 },
        }),
      ],
    });
    const source = node("svg", { children: [section] });

    expect(measure(source, section).measured).toEqual({ x: 0, y: 0, width: 1000, height: 400 });
  });
}

import { expect, test } from "bun:test";
import type { Element as XmlElement } from "@xmldom/xmldom";
import { inspectClassReference } from "./class-reference-integrity";
import {
  elements,
  group,
  mutate,
  rejects,
} from "./class-reference-integrity-fixture-node-cascade-svg";
export function registerColorRgb0degRgb(): void {
  test("inheritance edge祖先が非表示ならrejectする", () => {
    rejects(
      mutate((root) => {
        const edge = elements(root, "path").find(
          (element) => element.getAttribute("data-edge") === "true",
        ) as XmlElement;
        (edge.parentNode as XmlElement).setAttribute("style", "display:none");
      }),
      "invalid:element-invisible",
    );
  });
  test("outerbox fillとstrokeが両方noneならgeometryが残ってもrejectする", () => {
    rejects(
      mutate((root) => {
        const outer = elements(root, "g").find((element) =>
          group(element, "outer-path"),
        ) as XmlElement;
        const shape = Array.from(outer.childNodes).find(
          (child) => child.nodeType === 1,
        ) as XmlElement;
        shape.setAttribute("style", "fill:none!important;stroke:none!important");
      }),
      "invalid:outer-box-invisible-paint",
    );
  });
  test("未知paint serverは可視と仮定しない", () => {
    rejects(
      mutate((root) => {
        const edge = elements(root, "path").find(
          (element) => element.getAttribute("data-edge") === "true",
        ) as XmlElement;
        edge.setAttribute("style", "stroke:url(#unsupported-paint)!important");
      }),
      "unsupported:paint",
    );
  });
  test("inheritance edgeにstroke指定がなければrejectする", () => {
    rejects(
      mutate((root) => {
        for (const style of elements(root, "style"))
          style.textContent = (style.textContent ?? "").replace(/(?<![\w-])stroke:[^;{}]*;?/g, "");
      }),
      "invalid:edge-invisible-stroke",
    );
  });
  for (const color of [
    "rgb(0deg,0,0)",
    "rgb(0,0,0/1)",
    "hsl(0,0,0)",
    "rgb(0 0 0 1)",
    "rgba(0,,0,1)",
    "rgb(0%,0,0)",
    "rgb(0 0 0 /)",
  ]) {
    test(`不正functional paint ${color}を可視と認定しない`, () => {
      rejects(
        mutate((root) => {
          const edge = elements(root, "path").find(
            (element) => element.getAttribute("data-edge") === "true",
          ) as XmlElement;
          edge.setAttribute("style", `stroke:none!important;stroke:${color}!important`);
        }),
        "unsupported:color",
      );
    });
  }
  for (const color of [
    "rgb(0,20,40)",
    "rgba(0,20,40,0.5)",
    "rgb(0 20 40 / 50%)",
    "rgb(0% 20% 40%)",
    "hsl(0,20%,40%)",
    "hsla(0deg,20%,40%,0.5)",
    "hsl(0deg 20% 40% / 50%)",
  ]) {
    test(`標準functional paint ${color}は特定色に縛らず可視`, () => {
      const svg = mutate((root) => {
        const edge = elements(root, "path").find(
          (element) => element.getAttribute("data-edge") === "true",
        ) as XmlElement;
        edge.setAttribute("style", `STROKE:${color}!IMPORTANT;STROKE-WIDTH:2`);
      });
      expect(inspectClassReference(svg, "en").reasons).toEqual([]);
    });
  }
  test("大文字DISPLAY:noneも外枠の非表示としてrejectする", () => {
    rejects(
      mutate((root) => {
        const outer = elements(root, "g").find((element) =>
          group(element, "outer-path"),
        ) as XmlElement;
        outer.setAttribute("style", "DISPLAY:none");
      }),
      "invalid:element-invisible",
    );
  });
  test("大文字STROKE:none!importantも継承線を不可視にする", () => {
    rejects(
      mutate((root) => {
        const edge = elements(root, "path").find(
          (element) => element.getAttribute("data-edge") === "true",
        ) as XmlElement;
        edge.setAttribute("style", "STROKE:none!important");
      }),
      "invalid:edge-invisible-stroke",
    );
  });
  test("outer path display:NoNeも正規CSS非表示としてrejectする", () => {
    rejects(
      mutate((root) => {
        const outer = elements(root, "g").find((element) =>
          group(element, "outer-path"),
        ) as XmlElement;
        (elements(outer, "path")[0] as XmlElement).setAttribute("style", "display:NoNe!important");
      }),
      "invalid:element-invisible",
    );
  });
  test("root filter:opacity(0)の描画効果は未対応としてrejectする", () => {
    rejects(
      mutate((root) => root.setAttribute("style", "filter:opacity(0)!important")),
      "unsupported:visibility-effect:filter",
    );
  });
}

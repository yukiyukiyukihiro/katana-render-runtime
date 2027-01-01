import { expect, test } from "bun:test";
import type { Element as XmlElement } from "@xmldom/xmldom";
import { inspectClassReference } from "./class-reference-integrity";
import { elements, mutate, rejects } from "./class-reference-integrity-fixture-node-cascade-svg";
export function registerPropertyDxDyWidth(): void {
  for (const method of ["inline", "stylesheet"] as const) {
    test(`継承edge marker-start:none ${method}の実効CSSをrejectする`, () => {
      rejects(
        mutate((root) => {
          const edge = elements(root, "path").find((element) =>
            element.hasAttribute("marker-start"),
          ) as XmlElement;
          if (method === "inline") edge.setAttribute("style", "marker-start:none!important");
          if (method === "stylesheet") {
            const style = elements(root, "style")[0] as XmlElement;
            style.textContent = `${style.textContent ?? ""} path { MARKER-START:none!important; }`;
          }
        }),
        "invalid:marker-reference",
      );
    });
  }
  test("全文text fillとstrokeがnoneなら文字消失をrejectする", () => {
    rejects(
      mutate((root) => {
        for (const text of elements(root, "text"))
          text.setAttribute("style", "fill:none!important;stroke:none!important");
      }),
      "invalid:text-invisible-paint",
    );
  });
  test("表示文字tspan全部のopacity:0をrejectする", () => {
    rejects(
      mutate((root) => {
        for (const span of elements(root, "tspan"))
          span.setAttribute("style", "opacity:0!important");
      }),
      "invalid:element-invisible",
    );
  });
  test("表示文字tspanのpaint消失をrejectする", () => {
    rejects(
      mutate((root) => {
        for (const span of elements(root, "tspan"))
          span.setAttribute("style", "fill:none!important;stroke:none!important");
      }),
      "invalid:text-invisible-paint",
    );
  });
  test("ancestor marker noneはedge自身のmarker指定を上書きしない", () => {
    const svg = mutate((root) => {
      const edge = elements(root, "path").find((element) =>
        element.hasAttribute("marker-start"),
      ) as XmlElement;
      (edge.parentNode as XmlElement).setAttribute("style", "marker-start:none!important");
    });
    expect(inspectClassReference(svg, "en").accepted).toBe(true);
  });
  for (const filter of [
    "drop-shadow(-3px 7px 4px #abcd)",
    "drop-shadow(0 0 transparent)",
    "drop-shadow(9px -2px 1px rgb(20 40 60 / 30%))",
  ]) {
    test(`sourceを残す標準filter ${filter}は固定値に縛らず支持する`, () => {
      const svg = mutate((root) => root.setAttribute("style", `filter:${filter}!important`));
      expect(inspectClassReference(svg, "en").accepted).toBe(true);
    });
  }
  for (const filter of [
    "url(#hidden)",
    "drop-shadow(1px 2px black) opacity(0)",
    "drop-shadow(1deg 2px black)",
    "drop-shadow(1px 2px -1px black)",
    "drop-shadow(1px 2px rgb(0deg,0,0))",
    "drop-shadow(1px 2px none)",
  ]) {
    test(`未対応または不正filter ${filter}はrejectする`, () => {
      rejects(
        mutate((root) => root.setAttribute("style", `filter:${filter}!important`)),
        "unsupported:",
      );
    });
  }
  test("invalid displayの後置でnoneを覆うCSSは未対応としてrejectする", () => {
    rejects(
      mutate((root) =>
        root.setAttribute("style", "display:none!important;display:made-up!important"),
      ),
      "unsupported:display-value",
    );
  });
  test("marker shorthandの非表示指定は未対応としてrejectする", () => {
    rejects(
      mutate((root) => {
        const edge = elements(root, "path").find((element) =>
          element.hasAttribute("marker-start"),
        ) as XmlElement;
        edge.setAttribute("style", "marker:none!important");
      }),
      "unsupported:marker-shorthand",
    );
  });
  for (const property of [
    "d",
    "x",
    "y",
    "dx",
    "dy",
    "width",
    "height",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
  ]) {
    test(`属性計測に対応しないCSS geometry ${property}はrejectする`, () => {
      rejects(
        mutate((root) => {
          const edge = elements(root, "path").find((element) =>
            element.hasAttribute("marker-start"),
          ) as XmlElement;
          edge.setAttribute(
            "style",
            `${property}:${property === "d" ? 'path("M0 0L0 0")' : "0px"}!important`,
          );
        }),
        `unsupported:css-geometry:${property}`,
      );
    });
  }
}

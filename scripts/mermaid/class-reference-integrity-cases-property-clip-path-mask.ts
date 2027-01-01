import { expect, test } from "bun:test";
import type { Element as XmlElement } from "@xmldom/xmldom";
import { inspectClassReference } from "./class-reference-integrity";
import {
  current,
  elements,
  group,
  mutate,
  rejects,
} from "./class-reference-integrity-fixture-node-cascade-svg";
export function registerPropertyClipPathMask(): void {
  test("child endpointはnode境界から離れるとrejectする", () => {
    rejects(
      mutate((root) => {
        const edge = elements(root, "path").find(
          (element) => element.getAttribute("data-edge") === "true",
        ) as XmlElement;
        edge.setAttribute("d", `${edge.getAttribute("d")} l0,1`);
      }),
      "invalid:edge-endpoint",
    );
  });
  test("method欠落をmemberとは独立にrejectする", () => {
    rejects(
      mutate((root) => {
        const methods = elements(root, "g").find((element) =>
          group(element, "methods-group"),
        ) as XmlElement;
        const text = elements(methods, "text")[0] as XmlElement;
        text.parentNode?.removeChild(text);
      }),
      "invalid:content:methods-group",
    );
  });
  test("隠されたmemberの文字列と座標が残ってもrejectする", () => {
    rejects(
      mutate((root) => {
        const members = elements(root, "g").find((element) =>
          group(element, "members-group"),
        ) as XmlElement;
        members.setAttribute("style", "display:none");
      }),
      "invalid:element-invisible",
    );
  });
  test("親nodeが子の下にある配置をrejectする", () => {
    rejects(
      mutate((root) => {
        const node = elements(root, "g").find((element) => group(element, "node")) as XmlElement;
        node.setAttribute("transform", "translate(0,100000)");
      }),
      "invalid:parent-not-above",
    );
  });
  test("未対応CSStransformと不正XMLを未対応でrejectする", () => {
    rejects(
      mutate((root) => root.setAttribute("style", "transform:rotate(0deg)")),
      "unsupported:css-transform",
    );
    rejects(current("en").replace("</svg>", "</g>"), "unsupported:xml");
  });
  test("軸に平行なworldmatrixと色変更は正しい構造を保つ", () => {
    const svg = mutate((root) => {
      root.setAttribute("transform", "matrix(2,0,0,3,120,-50)");
      for (const style of elements(root, "style"))
        style.textContent = (style.textContent ?? "").replace(/#[a-fA-F0-9]{6}\b/g, "#123456");
    });
    expect(inspectClassReference(svg, "en").reasons).toEqual([]);
  });
  for (const target of ["ancestor", "shape"] as const) {
    for (const style of ["display:none", "visibility:hidden", "opacity:0"]) {
      test(`outerbox ${target} ${style} をrejectする`, () => {
        rejects(
          mutate((root) => {
            const outer = elements(root, "g").find((element) =>
              group(element, "outer-path"),
            ) as XmlElement;
            const shape = Array.from(outer.childNodes).find(
              (child) => child.nodeType === 1,
            ) as XmlElement;
            (target === "ancestor" ? outer : shape).setAttribute("style", style);
          }),
          "invalid:element-invisible",
        );
      });
    }
  }
  for (const property of ["clip-path", "mask", "mask-image"] as const) {
    test(`outerbox ${property}による消失は未対応としてrejectする`, () => {
      rejects(
        mutate((root) => {
          const outer = elements(root, "g").find((element) =>
            group(element, "outer-path"),
          ) as XmlElement;
          const document = root.ownerDocument;
          if (!document) throw new Error("SVG document missing");
          const effect = document.createElementNS(
            "http://www.w3.org/2000/svg",
            property === "mask" ? "mask" : "clipPath",
          );
          effect.setAttribute("id", "empty-box-effect");
          root.appendChild(effect);
          outer.setAttribute("style", `${property}:url(#empty-box-effect)`);
        }),
        `unsupported:svg-tag:${property === "mask" ? "mask" : "clipPath"}`,
      );
    });
  }
  for (const style of [
    "stroke:none!important",
    "stroke:transparent!important",
    "stroke:rgba(20,30,40,0)!important",
    "stroke-width:0!important",
    "stroke-opacity:0!important",
  ]) {
    test(`inheritance edge ${style} は不可視としてrejectする`, () => {
      rejects(
        mutate((root) => {
          const edge = elements(root, "path").find(
            (element) => element.getAttribute("data-edge") === "true",
          ) as XmlElement;
          edge.setAttribute("style", style);
        }),
        "invalid:edge-invisible-stroke",
      );
    });
  }
}

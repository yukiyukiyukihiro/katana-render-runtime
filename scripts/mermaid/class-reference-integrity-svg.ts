import { DOMParser, type Element as XmlElement } from "@xmldom/xmldom";
import { declarations, rules } from "./class-reference-integrity-declarations";
import {
  descendants,
  fail,
  named,
  numbers,
  numeric,
  type Point,
  point,
  type Rule,
  transform,
} from "./class-reference-integrity-language";
import { assertMarkerPaint, markerVertices } from "./class-reference-integrity-outer-box";
import { bounds } from "./class-reference-integrity-property-effect";
import { specified } from "./class-reference-integrity-specified";

function assertMarkerReference(marker: XmlElement, shape: XmlElement, vertices: Point[]) {
  const refX = numeric(marker.getAttribute("refX") ?? "0"),
    refY = numeric(marker.getAttribute("refY") ?? "0");
  const triangle = bounds(
    vertices.map((vertex) => point(transform(shape.getAttribute("transform") ?? ""), vertex)),
  );
  if (
    refX < triangle.left ||
    refX > triangle.right ||
    refY < triangle.top ||
    refY > triangle.bottom
  )
    return fail("invalid:marker-reference-outside");
  const viewBox = marker.getAttribute("viewBox");
  if (viewBox) {
    const values = numbers(viewBox);
    if (values.length !== 4 || (values[2] ?? 0) <= 0 || (values[3] ?? 0) <= 0)
      return fail("unsupported:marker-viewbox");
  }
}
export function hollowMarker(marker: XmlElement, css: Rule[]): number {
  if (
    marker.getAttribute("markerUnits") !== "userSpaceOnUse" ||
    marker.getAttribute("orient") !== "auto"
  )
    return fail("unsupported:marker-coordinate-system");
  const width = numeric(marker.getAttribute("markerWidth") ?? ""),
    height = numeric(marker.getAttribute("markerHeight") ?? "");
  if (width <= 0 || height <= 0) return fail("invalid:marker-size");
  const children = Array.from(marker.childNodes).filter(
    (child): child is XmlElement => child.nodeType === 1,
  );
  if (children.length !== 1) return fail("unsupported:marker-shapes");
  const shape = children[0] as XmlElement;
  assertMarkerReference(marker, shape, markerVertices(shape));
  assertMarkerPaint(shape, marker, css);
  // 接続線の短縮を marker の実寸法内だけ許容する。図固有の座標は使わない。
  return Math.max(width, height);
}
function assertSvgSchema(root: XmlElement) {
  const all = [root, ...descendants(root)];
  const nodes = [
    ...Array.from(root.ownerDocument?.childNodes ?? []),
    ...all.flatMap((element) => Array.from(element.childNodes)),
  ];
  if (nodes.some((node) => node.nodeType === 7))
    return fail("unsupported:xml-processing-instruction");
  const tags = new Set(
    "svg g defs style text tspan path rect circle polygon marker filter feDropShadow linearGradient stop".split(
      " ",
    ),
  );
  const attributes = new Set(
    "id class role aria-roledescription cx cy d dx dy fill flood-color flood-opacity font-family font-size font-style font-weight gradientUnits height marker-start marker-mid marker-end markerHeight markerUnits markerWidth offset orient points r rx ry refX refY stdDeviation stop-color stop-opacity stroke stroke-opacity stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin stroke-miterlimit stroke-width fill-opacity display visibility opacity filter clip clip-path mask mask-image overflow style transform viewBox width x x1 x2 y y1 y2 text-anchor".split(
      " ",
    ),
  );
  for (const element of all) assertSvgElementSchema(element, tags, attributes);
}
function assertSvgElementSchema(element: XmlElement, tags: Set<string>, attributes: Set<string>) {
  if (element.namespaceURI !== "http://www.w3.org/2000/svg")
    return fail("unsupported:svg-namespace");
  if (!tags.has(element.localName ?? "")) return fail(`unsupported:svg-tag:${element.localName}`);
  for (const attribute of Array.from(element.attributes))
    assertSvgAttributeSchema(attribute.name, attribute.namespaceURI, attributes);
}
function assertSvgAttributeSchema(name: string, namespace: string | null, attributes: Set<string>) {
  if (namespace === "http://www.w3.org/2000/xmlns/") return;
  if (namespace) return fail("unsupported:svg-attribute-namespace");
  if (!attributes.has(name) && !/^(?:data-|aria-)/.test(name))
    return fail(`unsupported:svg-attribute:${name}`);
}
export function readSvg(svg: string): { root: XmlElement; css: Rule[] } {
  if (/<!DOCTYPE|<!ENTITY/i.test(svg)) return fail("unsupported:xml-external-declaration");
  const document = new DOMParser({
    onError: (_level, message) => fail(`unsupported:xml:${message}`),
  }).parseFromString(svg, "image/svg+xml");
  const root = document.documentElement;
  if (root?.localName !== "svg" || root.namespaceURI !== "http://www.w3.org/2000/svg")
    return fail("unsupported:svg-root");
  if (
    ["svg", "foreignObject", "use", "script", "animate", "animateTransform", "set"].some(
      (name) => named(root, name).length,
    )
  )
    return fail("unsupported:svg-embedded-layout");
  assertSvgSchema(root);
  const css = rules(root);
  if (
    css.some((rule) =>
      ["transform", "translate", "rotate", "scale"].some((property) => rule.values.has(property)),
    ) ||
    [root, ...descendants(root)].some((element) =>
      ["transform", "translate", "rotate", "scale"].some((property) =>
        declarations(element.getAttribute("style") ?? "").has(property),
      ),
    )
  )
    return fail("unsupported:css-transform");
  for (const element of [root, ...descendants(root)])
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
    ])
      if (specified(element, property, css, false))
        return fail(`unsupported:css-geometry:${property}`);
  return { root, css };
}

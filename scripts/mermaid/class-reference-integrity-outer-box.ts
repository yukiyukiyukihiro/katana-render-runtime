import type { Element as XmlElement } from "@xmldom/xmldom";
import {
  type Box,
  classes,
  descendants,
  fail,
  NUMBER,
  named,
  normalized,
  numbers,
  numeric,
  type Point,
  parent,
  point,
  type Rule,
  world,
} from "./class-reference-integrity-language";
import { bounds, pathPoints } from "./class-reference-integrity-property-effect";
import {
  assertVisible,
  assertVisibleTree,
  paintPresent,
  visibleFill,
} from "./class-reference-integrity-source-preserving-filter";
import { computed, fontSize } from "./class-reference-integrity-specified";
export function outerBox(node: XmlElement, css: Rule[]): Box {
  const outers = descendants(node).filter((element) => classes(element).includes("outer-path"));
  const shapes = outers.flatMap((outer) =>
    Array.from(outer.childNodes).filter((child): child is XmlElement => child.nodeType === 1),
  );
  const shape = shapes.find(
    (element) =>
      element.localName === "rect" ||
      (element.localName === "path" && element.getAttribute("fill") !== "none"),
  );
  if (!shape) return fail("unsupported:outer-box-shape");
  assertVisibleTree(shape, css);
  if (!visibleFill(shape, css) && !visibleStroke(shape, css))
    return fail("invalid:outer-box-invisible-paint");
  let vertices: Point[];
  if (shape.localName === "rect") {
    const x = numeric(shape.getAttribute("x") ?? "0"),
      y = numeric(shape.getAttribute("y") ?? "0");
    const width = numeric(shape.getAttribute("width") ?? ""),
      height = numeric(shape.getAttribute("height") ?? "");
    if (width <= 0 || height <= 0) return fail("invalid:outer-box-size");
    vertices = [
      [x, y],
      [x + width, y],
      [x + width, y + height],
      [x, y + height],
    ];
  } else vertices = pathPoints(shape.getAttribute("d") ?? "", false);
  assertRectangle(vertices);
  const box = bounds(vertices.map((p) => point(world(shape), p)));
  if (
    ![box.left, box.top, box.right, box.bottom].every(Number.isFinite) ||
    box.right <= box.left ||
    box.bottom <= box.top
  )
    return fail("invalid:outer-box-size");
  return box;
}
function assertRectangle(vertices: Point[]) {
  if (
    vertices.length !== 4 ||
    new Set(vertices.map(([x]) => x)).size !== 2 ||
    new Set(vertices.map(([, y]) => y)).size !== 2 ||
    new Set(vertices.map((p) => p.join(","))).size !== 4
  )
    return fail("unsupported:outer-box-rectangle");
  for (let index = 0; index < vertices.length; index++) {
    const a = vertices[index] as Point,
      b = vertices[(index + 1) % vertices.length] as Point;
    if (a[0] !== b[0] && a[1] !== b[1]) return fail("unsupported:outer-box-crossing");
  }
}
export function assertContent(node: XmlElement, group: string, expected: string[]) {
  const groups = descendants(node).filter((element) => classes(element).includes(group));
  if (groups.length !== 1) return fail(`unsupported:content-group:${group}`);
  const actual = named(groups[0] as XmlElement, "text")
    .map((text) => normalized(text.textContent ?? ""))
    .sort();
  if (JSON.stringify(actual) !== JSON.stringify([...expected].sort()))
    return fail(`invalid:content:${group}:${JSON.stringify(actual)}`);
}
export function markerVertices(shape: XmlElement): Point[] {
  let vertices: Point[];
  if (shape.localName === "polygon") {
    const args = numbers(shape.getAttribute("points") ?? "");
    if (args.length !== 6) return fail("invalid:marker-triangle");
    const [x1, y1, x2, y2, x3, y3] = args as [number, number, number, number, number, number];
    vertices = [
      [x1, y1],
      [x2, y2],
      [x3, y3],
    ];
  } else if (shape.localName === "path" && /[zZ]\s*$/.test(shape.getAttribute("d") ?? ""))
    vertices = pathPoints(shape.getAttribute("d") ?? "", false);
  else return fail("unsupported:marker-triangle-schema");
  if (vertices.length !== 3) return fail("invalid:marker-triangle");
  const [a, b, c] = vertices as [Point, Point, Point];
  if ((b[0] - a[0]) * (c[1] - a[1]) === (b[1] - a[1]) * (c[0] - a[0]))
    return fail("invalid:marker-triangle-area");
  return vertices;
}
function assertSolidStroke(element: XmlElement, css: Rule[]) {
  const value = computed(element, "stroke-dasharray", css, "none").trim().toLowerCase();
  if (value === "none") return;
  const parts = value.split(/\s*,\s*|\s+/);
  if (!parts.length || parts.some((part) => !new RegExp(`^${NUMBER}(?:px|%)?$`).test(part)))
    return fail("unsupported:stroke-dasharray-schema");
  const lengths = parts.map((part) => numeric(part.replace(/px$|%$/, "")));
  if (lengths.some((value) => value < 0)) return fail("unsupported:stroke-dasharray-negative");
  const pattern = lengths.length % 2 === 0 ? lengths : [...lengths, ...lengths];
  if (pattern.some((value, index) => index % 2 === 1 && value !== 0))
    return fail("unsupported:stroke-nonsolid-dash");
}
export function visibleStroke(element: XmlElement, css: Rule[]): boolean {
  const visible =
    paintPresent(element, "stroke", css, "none") &&
    numeric(computed(element, "stroke-width", css, "1").replace(/px$/, "")) > 0 &&
    numeric(computed(element, "stroke-opacity", css, "1")) > 0;
  if (visible) assertSolidStroke(element, css);
  return visible;
}
export function assertTextVisible(text: XmlElement, css: Rule[]) {
  for (const element of [text, ...named(text, "tspan")]) {
    if (!(element.textContent ?? "").trim()) continue;
    assertVisibleTree(element, css);
    const hasDirectText = Array.from(element.childNodes).some(
      (child) => [3, 4].includes(child.nodeType) && (child.nodeValue ?? "").trim() !== "",
    );
    if (hasDirectText) fontSize(element, css);
    if (hasDirectText && !visibleFill(element, css) && !visibleStroke(element, css))
      return fail("invalid:text-invisible-paint");
  }
}
export function assertMarkerPaint(shape: XmlElement, marker: XmlElement, css: Rule[]) {
  if (paintPresent(shape, "fill", css, "black")) return fail("invalid:marker-not-hollow");
  if (!visibleStroke(shape, css)) return fail("invalid:marker-invisible-stroke");
  for (
    let element: XmlElement | null = shape;
    element && element !== parent(marker);
    element = parent(element)
  ) {
    assertVisible(element, css);
  }
}

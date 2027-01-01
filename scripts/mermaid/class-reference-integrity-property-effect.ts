import type { Element as XmlElement } from "@xmldom/xmldom";
import { declarations } from "./class-reference-integrity-declarations";
import {
  type Box,
  fail,
  NUMBER,
  numeric,
  type Point,
  type Rule,
} from "./class-reference-integrity-language";
import { computed, matches } from "./class-reference-integrity-specified";

function segmentEndpoint(command: string, args: number[], current: Point): Point {
  const upper = command.toUpperCase();
  const relative = command !== upper;
  const last = args.length - 2;
  let next: Point = [args[last] ?? 0, args[last + 1] ?? 0];
  if (upper === "H") next = [args[0] ?? 0, relative ? 0 : current[1]];
  if (upper === "V") next = [relative ? 0 : current[0], args[0] ?? 0];
  return relative ? [current[0] + next[0], current[1] + next[1]] : next;
}
function pathArgumentCount(command: string, curved: boolean): number {
  const upper = command.toUpperCase();
  const count = new Map([
    ["M", 2],
    ["L", 2],
    ["H", 1],
    ["V", 1],
    ["C", 6],
    ["Q", 4],
  ]).get(upper);
  if (!count || (!curved && ["C", "Q"].includes(upper)))
    return fail(`unsupported:path-command:${command}`);
  return count;
}
type PathCursor = { index: number; command: string };
function pathSegment(tokens: string[], cursor: PathCursor, curved: boolean): number[] | null {
  if (/^[a-zA-Z]$/.test(tokens[cursor.index] ?? "")) cursor.command = tokens[cursor.index++] ?? "";
  if (cursor.command.toUpperCase() === "Z") {
    if (cursor.index !== tokens.length) return fail("unsupported:path-after-close");
    return null;
  }
  const count = pathArgumentCount(cursor.command, curved);
  const args = tokens.slice(cursor.index, cursor.index + count).map(numeric);
  if (args.length !== count) return fail("unsupported:path-arguments");
  cursor.index += count;
  return args;
}
export function pathPoints(value: string, curved: boolean): Point[] {
  const tokens = value.match(new RegExp(`[a-zA-Z]|${NUMBER}`, "g")) ?? [];
  const remainder = value.replace(new RegExp(`[a-zA-Z]|${NUMBER}`, "g"), "").replace(/[\s,]/g, "");
  if (remainder || !tokens.length) return fail(`unsupported:path:${value}`);
  const result: Point[] = [];
  const cursor: PathCursor = { index: 0, command: "" };
  let current: Point = [0, 0];
  while (cursor.index < tokens.length) {
    const args = pathSegment(tokens, cursor, curved);
    if (args === null) break;
    const upper = cursor.command.toUpperCase();
    if (upper === "M" && result.length) return fail("unsupported:path-subpath");
    current = segmentEndpoint(cursor.command, args, current);
    result.push(current);
    if (upper === "M") cursor.command = cursor.command === upper ? "L" : "l";
  }
  if (!/^[Mm]/.test(value.trim())) return fail("unsupported:path-no-move");
  return result;
}
export function bounds(points: Point[]): Box {
  return {
    left: Math.min(...points.map(([x]) => x)),
    right: Math.max(...points.map(([x]) => x)),
    top: Math.min(...points.map(([, y]) => y)),
    bottom: Math.max(...points.map(([, y]) => y)),
  };
}
function appliedProperties(element: XmlElement, css: Rule[]): Set<string> {
  const applied = new Set(declarations(element.getAttribute("style") ?? "").keys());
  for (const rule of css)
    if (matches(element, rule.selector))
      for (const property of rule.values.keys()) applied.add(property);
  return applied;
}
const TEXT_METADATA_PROPERTIES = new Set(
  "font-family font-size font-weight font-style text-anchor line-height text-align vertical-align cursor background background-color margin".split(
    " ",
  ),
);
const PAINT_PROPERTIES = new Set(
  "color fill fill-opacity stroke stroke-opacity stroke-width stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin stroke-miterlimit marker marker-start marker-mid marker-end display visibility opacity filter clip clip-path mask mask-image overflow".split(
    " ",
  ),
);
function assertPropertyEffect(element: XmlElement, css: Rule[], property: string) {
  if (property.startsWith("--") || TEXT_METADATA_PROPERTIES.has(property)) return;
  if (property === "max-width") {
    const value = computed(element, property, css, "none").trim();
    if (
      element.localName !== "svg" ||
      !new RegExp(`^${NUMBER}px$`).test(value) ||
      numeric(value.slice(0, -2)) <= 0
    )
      return fail("unsupported:viewport-max-width");
    return;
  }
  if (property.startsWith("animation") || property.startsWith("transition")) {
    const value = computed(element, property, css, "none").trim().toLowerCase();
    if (
      ["animation", "animation-name", "transition", "transition-property"].includes(property) &&
      value === "none"
    )
      return;
    return fail(`unsupported:active-css-effect:${property}`);
  }
  if (!PAINT_PROPERTIES.has(property)) return fail(`unsupported:css-property-effect:${property}`);
}
export function assertDeclarationSchema(element: XmlElement, css: Rule[]) {
  for (const property of appliedProperties(element, css))
    assertPropertyEffect(element, css, property);
  const overflow = computed(element, "overflow", css, "visible").trim().toLowerCase();
  if (overflow !== "visible") return fail("unsupported:visibility-effect:overflow");
  const cap = computed(element, "stroke-linecap", css, "butt").trim().toLowerCase();
  if (!["butt", "round", "square"].includes(cap)) return fail("unsupported:stroke-linecap");
  const join = computed(element, "stroke-linejoin", css, "miter").trim().toLowerCase();
  if (!["miter", "round", "bevel"].includes(join)) return fail("unsupported:stroke-linejoin");
}

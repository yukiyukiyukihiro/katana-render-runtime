import type { Element as XmlElement } from "@xmldom/xmldom";
import { fail, NUMBER, numeric, parent, type Rule } from "./class-reference-integrity-language";
import { assertDeclarationSchema } from "./class-reference-integrity-property-effect";
import { computed } from "./class-reference-integrity-specified";

function assertSourcePreservingFilter(element: XmlElement, css: Rule[]) {
  const value = computed(element, "filter", css, "none").trim().toLowerCase();
  if (value === "none") return;
  const shadow = value.match(/^drop-shadow\(\s*(.+?)\s*\)$/)?.[1];
  if (!shadow) return fail("unsupported:visibility-effect:filter");
  const unit = `${NUMBER}(?:px)?`;
  const match = shadow.match(new RegExp(`^(${unit})\\s+(${unit})(?:\\s+(${unit}))?(?:\\s+(.+))?$`));
  if (!match) return fail("unsupported:filter-drop-shadow-schema");
  for (const lengthValue of match.slice(1, 4).filter((part) => part !== undefined)) {
    const amount = numeric(lengthValue.replace(/px$/, ""));
    if (amount !== 0 && !lengthValue.endsWith("px"))
      return fail("unsupported:filter-drop-shadow-unit");
  }
  if (match[3] !== undefined && numeric(match[3].replace(/px$/, "")) < 0)
    return fail("unsupported:filter-drop-shadow-blur");
  let color = match[4];
  if (color === "currentcolor")
    color = computed(element, "color", css, "black").trim().toLowerCase();
  if (color !== undefined) {
    if (color === "none") return fail("unsupported:filter-drop-shadow-color");
    paintValuePresent(color);
  }
}
export function assertVisible(element: XmlElement, css: Rule[]) {
  assertDeclarationSchema(element, css);
  assertSourcePreservingFilter(element, css);
  for (const property of ["clip-path", "mask", "mask-image", "clip"]) {
    const value = computed(element, property, css, "none").trim().toLowerCase();
    const defaults = property === "clip" ? ["none", "auto"] : ["none"];
    if (!defaults.includes(value)) return fail(`unsupported:visibility-effect:${property}`);
  }
  const display = computed(element, "display", css, "inline").trim().toLowerCase();
  const displayKeywords = ["none", "inline", "block", "inline-block"];
  if (!displayKeywords.includes(display)) return fail("unsupported:display-value");
  if (
    numeric(computed(element, "opacity", css, "1")) <= 0 ||
    display === "none" ||
    computed(element, "visibility", css, "visible").trim().toLowerCase() !== "visible"
  )
    return fail("invalid:element-invisible");
}
export function assertVisibleTree(element: XmlElement, css: Rule[]) {
  for (let current: XmlElement | null = element; current; current = parent(current))
    assertVisible(current, css);
}
const CSS_COLOR_NAMES = new Set(
  "aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen".split(
    " ",
  ),
);
function colorArguments(body: string): {
  channels: string[];
  alpha: string | null;
  legacy: boolean;
} {
  if (body.includes(",")) {
    if (body.includes("/")) return fail("unsupported:color-mixed-separators");
    const tokens = body.split(",").map((token) => token.trim());
    if (tokens.length !== 3 && tokens.length !== 4) return fail("unsupported:color-legacy-arity");
    return { channels: tokens.slice(0, 3), alpha: tokens[3] ?? null, legacy: true };
  }
  const parts = body.trim().split("/");
  if (parts.length > 2) return fail("unsupported:color-alpha-separator");
  const channels = (parts[0] ?? "").trim().split(/\s+/);
  if (channels.length !== 3) return fail("unsupported:color-modern-arity");
  return { channels, alpha: parts[1]?.trim() ?? null, legacy: false };
}
function colorComponent(value: string, percentageRequired: boolean): number {
  const suffix = percentageRequired ? "%" : "%?";
  if (!new RegExp(`^${NUMBER}${suffix}$`).test(value))
    return fail(`unsupported:color-component:${value}`);
  return numeric(value.replace(/%$/, ""));
}
function validateColorChannels(family: string, channels: string[], legacy: boolean) {
  if (family.startsWith("hsl")) {
    const hue = channels[0] ?? "";
    if (!new RegExp(`^${NUMBER}(?:deg)?$`).test(hue)) return fail(`unsupported:color-hue:${hue}`);
    numeric(hue.replace(/deg$/, ""));
    colorComponent(channels[1] ?? "", true);
    colorComponent(channels[2] ?? "", true);
    return;
  }
  for (const channel of channels) colorComponent(channel, false);
  if (legacy && new Set(channels.map((channel) => channel.endsWith("%"))).size !== 1)
    return fail("unsupported:color-legacy-mixed-units");
}
function functionalPaint(value: string): boolean {
  const match = value.match(/^(rgba?|hsla?)\(([^()]*)\)$/);
  if (!match) return fail(`unsupported:paint:${value}`);
  const { channels, alpha, legacy } = colorArguments(match[2] ?? "");
  validateColorChannels(match[1] ?? "", channels, legacy);
  return alpha === null || colorComponent(alpha, false) > 0;
}
export function paintPresent(
  element: XmlElement,
  property: string,
  css: Rule[],
  fallback: string,
): boolean {
  let value = computed(element, property, css, fallback).trim().toLowerCase();
  if (value === "currentcolor")
    value = computed(element, "color", css, "black").trim().toLowerCase();
  return paintValuePresent(value);
}
function paintValuePresent(value: string): boolean {
  if (["none", "transparent"].includes(value)) return false;
  if (/^#[a-f\d]{3}$|^#[a-f\d]{6}$/.test(value)) return true;
  if (/^#[a-f\d]{4}$|^#[a-f\d]{8}$/.test(value))
    return Number.parseInt(value.slice(value.length === 5 ? -1 : -2), 16) > 0;
  if (CSS_COLOR_NAMES.has(value)) return true;
  return functionalPaint(value);
}
export function visibleFill(element: XmlElement, css: Rule[]): boolean {
  return (
    paintPresent(element, "fill", css, "black") &&
    numeric(computed(element, "fill-opacity", css, "1")) > 0
  );
}

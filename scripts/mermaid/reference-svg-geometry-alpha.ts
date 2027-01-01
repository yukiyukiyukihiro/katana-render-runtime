import {
  type CssNode,
  type Declaration,
  generate,
  type List,
  type ListItem,
  parse,
  walk,
} from "css-tree";
import {
  CSS_FUNCTION,
  PAINT_PROPERTIES,
} from "./reference-svg-geometry-complete-paint-projected-target";
export function removePaintDeclarations(ast: ReturnType<typeof parse>) {
  walk(ast, (node: CssNode, item: ListItem<CssNode>, list: List<CssNode>) => {
    if (node.type === "Declaration" && PAINT_PROPERTIES.has(node.property.toLowerCase())) {
      list.remove(item);
    }
  });
  walk(ast, {
    reverse: true,
    enter(node: CssNode, item: ListItem<CssNode>, list: List<CssNode>) {
      if (node.type === "Rule" && node.block.children.isEmpty) list.remove(item);
      if (node.type === "Atrule" && node.block?.children.isEmpty) list.remove(item);
    },
  });
}
export function canonicalDeclaration(node: Declaration) {
  if (!PAINT_PROPERTIES.has(node.property.toLowerCase())) return;
  let hasUrlReference = false;
  walk(node.value, (child) => {
    if (child.type === "Url") hasUrlReference = true;
  });
  if (hasUrlReference) return;
  const value = generate(node.value);
  const token = paintToken(value);
  node.value = parse(token, { context: "value" }) as Declaration["value"];
}
export function paintToken(value: string): string {
  const normalized = value.trim().toLowerCase();
  if (normalized === "none") return "none";
  return `krr-neutral-paint/${paintAlpha(normalized)}`;
}
function paintAlpha(value: string): string {
  if (value === "transparent") return "0";
  if (value === "currentcolor") return "currentColor";
  const hex = value.match(/^#([\da-f]{3,8})$/i)?.[1];
  if (hex !== undefined) return hexAlpha(hex);
  const functionMatch = value.match(CSS_FUNCTION);
  if (functionMatch !== null) return functionAlpha(functionMatch, value);
  if (/^[a-z][a-z\d-]*$/i.test(value)) return value === "transparent" ? "0" : "1";
  throw new Error(`Neutral geometry does not support paint syntax: ${value}`);
}
function hexAlpha(hex: string): string {
  if (![3, 4, 6, 8].includes(hex.length)) {
    throw new Error(`Neutral geometry does not support paint syntax: #${hex}`);
  }
  if (hex.length === 4) return normalizeAlpha(Number.parseInt(hex[3] ?? "0", 16) / 15);
  if (hex.length === 8) return normalizeAlpha(Number.parseInt(hex.slice(6), 16) / 255);
  return "1";
}
function functionAlpha(match: RegExpMatchArray, value: string): string {
  const family = match[1]?.toLowerCase() ?? "";
  const components = (match[2] ?? "").trim();
  const parts = components.includes(",")
    ? components.split(",").map((part) => part.trim())
    : components.replace("/", " ").split(/\s+/);
  if (parts.length === 3 && ["rgb", "hsl"].includes(family)) return "1";
  if (parts.length !== 4 || !["rgb", "rgba", "hsl", "hsla"].includes(family))
    throw new Error(`Neutral geometry does not support paint syntax: ${value}`);
  const alphaText = parts[3] ?? "";
  const alpha = Number.parseFloat(alphaText.replace(/%$/, ""));
  if (!Number.isFinite(alpha)) {
    throw new Error(`Neutral geometry has invalid paint alpha: ${value}`);
  }
  return normalizeAlpha(alphaText.endsWith("%") ? alpha / 100 : alpha);
}
function normalizeAlpha(value: number): string {
  if (!Number.isFinite(value)) throw new Error("Neutral geometry paint alpha is not finite");
  return Math.min(1, Math.max(0, value)).toString();
}

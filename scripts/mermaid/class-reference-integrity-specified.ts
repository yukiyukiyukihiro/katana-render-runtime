import type { Element as XmlElement } from "@xmldom/xmldom";
import {
  declarations,
  matchesAttribute,
  selectorTokens,
  simpleSelector,
} from "./class-reference-integrity-declarations";
import {
  type CascadePriority,
  classes,
  type Declaration,
  fail,
  NUMBER,
  named,
  numeric,
  type Point,
  parent,
  point,
  type Rule,
  type Specificity,
  world,
} from "./class-reference-integrity-language";

function matchesSimple(element: XmlElement, selector: string): boolean {
  const parsed = simpleSelector(selector);
  if (parsed.tag && parsed.tag !== "*" && parsed.tag !== element.localName) return false;
  return parsed.parts.every((part) => matchesSelectorPart(element, part));
}
function matchesSelectorPart(element: XmlElement, match: RegExpMatchArray): boolean {
  if (match[1]) return element.getAttribute("id") === match[1];
  if (match[2]) return classes(element).includes(match[2]);
  if (match[6]) return parent(element) === null;
  const value = element.getAttribute(match[3] ?? "");
  if (value === null) return false;
  return matchesAttribute(value, match[4] ?? "", match[5] ?? "");
}
function matchingAncestor(element: XmlElement, token: string): XmlElement | null {
  let current = parent(element);
  while (current && !matchesSimple(current, token)) current = parent(current);
  return current;
}
export function matches(element: XmlElement, selector: string): boolean {
  // 属性の空白を保持し、子結合子など未対応の構文は推測しない。
  const tokens = selectorTokens(selector);
  let current = element;
  if (!matchesSimple(current, tokens.pop() ?? "")) return false;
  for (const token of tokens.reverse()) {
    const ancestor = matchingAncestor(current, token);
    if (!ancestor) return false;
    current = ancestor;
  }
  return true;
}
function presentationDeclaration(
  element: XmlElement,
  property: string,
  includeAttribute: boolean,
): Declaration | undefined {
  return includeAttribute && element.hasAttribute(property)
    ? { value: element.getAttribute(property) ?? "", important: false }
    : undefined;
}
function cascadePriority(
  declaration: Declaration,
  specificity: Specificity,
  inline = false,
): CascadePriority {
  return [declaration.important ? 1 : 0, inline ? 1 : 0, ...specificity];
}
function atLeastPriority(candidate: CascadePriority, selected?: CascadePriority): boolean {
  if (!selected) return true;
  // 各段は桁上がりしないため、クラス数でIDやinlineの優先順位を覆さない。
  for (const index of [0, 1, 2, 3, 4] as const) {
    if (candidate[index] !== selected[index]) return candidate[index] > selected[index];
  }
  return true;
}
export function specified(
  element: XmlElement,
  property: string,
  css: Rule[],
  includeAttribute = true,
): Declaration | undefined {
  let selected = presentationDeclaration(element, property, includeAttribute);
  let priority: CascadePriority | undefined = selected ? [0, 0, 0, 0, 0] : undefined;
  for (const rule of css) {
    const declaration = rule.values.get(property);
    if (!declaration || !matches(element, rule.selector)) continue;
    const candidate = cascadePriority(declaration, rule.specificity);
    if (atLeastPriority(candidate, priority)) {
      selected = declaration;
      priority = candidate;
    }
  }
  const inline = declarations(element.getAttribute("style") ?? "").get(property);
  if (inline && atLeastPriority(cascadePriority(inline, [0, 0, 0], true), priority))
    selected = inline;
  return selected;
}
export function computed(
  element: XmlElement,
  property: string,
  css: Rule[],
  fallback: string,
): string {
  const selected = specified(element, property, css);
  if (selected && selected.value.trim().toLowerCase() !== "inherit") return selected.value;
  const outer = parent(element);
  return outer ? computed(outer, property, css, fallback) : fallback;
}
export function fontSize(element: XmlElement, css: Rule[]): number {
  const value = computed(element, "font-size", css, "");
  if (!value || !new RegExp(`^${NUMBER}(?:px)?$`).test(value))
    return fail(`unsupported:font-size:${value}`);
  const size = numeric(value.replace(/px$/, ""));
  if (size <= 0) return fail("unsupported:font-size-positive");
  return size;
}
function length(value: string | null, element: XmlElement, css: Rule[]): number {
  if (value === null || value === "") return 0;
  if (value.endsWith("em")) return numeric(value.slice(0, -2)) * fontSize(element, css);
  return numeric(value.replace(/px$/, ""));
}
export function textAnchor(text: XmlElement, css: Rule[]): Point {
  const rows = named(text, "tspan").filter((span) => classes(span).includes("row"));
  if (rows.length > 1) return fail("unsupported:text-multiple-rows");
  const row = rows[0] ?? text;
  if (
    [text, row].some((element) =>
      ["rotate", "textLength", "lengthAdjust"].some((attribute) => element.hasAttribute(attribute)),
    )
  )
    return fail("unsupported:text-layout-attribute");
  const x =
    length(row.getAttribute("x") ?? text.getAttribute("x"), row, css) +
    length(row.getAttribute("dx"), row, css);
  const y =
    length(row.getAttribute("y") ?? text.getAttribute("y"), row, css) +
    length(row.getAttribute("dy"), row, css);
  for (const child of named(row, "tspan"))
    if (["x", "y", "dx", "dy", "rotate"].some((attr) => child.hasAttribute(attr)))
      return fail("unsupported:text-positioned-inner-run");
  return point(world(row), [x, y]);
}

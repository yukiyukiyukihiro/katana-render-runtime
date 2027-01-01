import { createHash } from "node:crypto";
import type { Element as XmlElement } from "@xmldom/xmldom";
import { generate, parse, walk } from "css-tree";
import {
  canonicalDeclaration,
  paintToken,
  removePaintDeclarations,
} from "./reference-svg-geometry-alpha";
import {
  assertSvgNeutralizable,
  idAliases,
  type NeutralSvgSource,
  PAINT_PROPERTIES,
  parseSvg,
} from "./reference-svg-geometry-complete-paint-projected-target";
export function canonicalAttribute(
  name: string,
  value: string,
  ids: Map<string, string>,
  ignorePaintDeclarations = false,
): string {
  const normalizedName = name.toLowerCase();
  if (normalizedName === "id") return ids.get(value) ?? value;
  if (normalizedName === "style")
    return canonicalCss(value, "declarationList", ids, ignorePaintDeclarations);
  if (PAINT_PROPERTIES.has(normalizedName)) {
    return value.trim().toLowerCase().startsWith("url(")
      ? canonicalAttributeReferences(normalizedName, value, ids)
      : paintToken(value);
  }
  return canonicalAttributeReferences(normalizedName, value, ids);
}
export function canonicalCss(
  source: string,
  context: "stylesheet" | "declarationList",
  ids: Map<string, string>,
  ignorePaintDeclarations = false,
): string {
  const ast = parse(source, { context });
  if (ignorePaintDeclarations) removePaintDeclarations(ast);
  walk(ast, (node) => {
    if (node.type === "Declaration") canonicalDeclaration(node);
    if (node.type === "IdSelector") node.name = referenceAlias(node.name, ids);
    if (node.type === "Url" && node.value.startsWith("#")) {
      node.value = `#${referenceAlias(node.value.slice(1), ids)}`;
    }
  });
  return generate(ast);
}
function referenceAlias(id: string, ids: Map<string, string>): string {
  const existing = ids.get(id);
  return existing ?? "krr-unresolved-reference";
}
function canonicalAttributeReferences(
  name: string,
  value: string,
  ids: Map<string, string>,
): string {
  if (name === "href" || name.endsWith(":href")) {
    if (!value.startsWith("#")) return value;
    const id = value.slice(1);
    return `#${referenceAlias(id, ids)}`;
  }
  if (name === "aria-labelledby" || name === "aria-describedby") {
    return value
      .split(/\s+/)
      .map((id) => referenceAlias(id, ids))
      .join(" ");
  }
  return value.replace(
    /url\(\s*(['"]?)#([^\s)'"]+)\1\s*\)/g,
    (_reference, _quote: string, id: string) => `url(#${referenceAlias(id, ids)})`,
  );
}
function canonicalElement(element: XmlElement, ids: Map<string, string>): unknown {
  const attributes = Array.from(element.attributes)
    .map(
      (attribute) =>
        [attribute.name, canonicalAttribute(attribute.name, attribute.value, ids)] as const,
    )
    .sort(([left], [right]) => left.localeCompare(right));
  const children = Array.from(element.childNodes).flatMap((child) => {
    if (child.nodeType === 1) return [canonicalElement(child as XmlElement, ids)];
    if (child.nodeType !== 3 && child.nodeType !== 4) return [];
    const text = child.nodeValue ?? "";
    if (text.trim() === "" && !textBearing(element)) return [];
    return [element.localName === "style" ? canonicalCss(text, "stylesheet", ids) : text];
  });
  return { name: element.nodeName, attributes, children };
}
export function textBearing(element: XmlElement): boolean {
  return ["text", "tspan", "textPath", "title", "desc"].includes(element.localName ?? "");
}
export function prepareNeutralSvg(source: string): NeutralSvgSource {
  const root = parseSvg(source);
  const ids = idAliases(root);
  assertSvgNeutralizable(root);
  const signature = JSON.stringify(canonicalElement(root, ids));
  return {
    svg: source,
    signature,
    signatureSha256: digest(signature),
  };
}
export function digest(value: string): string {
  return createHash("sha256").update(value).digest("hex");
}
export function attributeMap(
  element: XmlElement,
  comparePaintAttributes: boolean,
): Map<string, string> {
  return new Map(
    Array.from(element.attributes)
      .filter(
        (attribute) =>
          comparePaintAttributes || !PAINT_PROPERTIES.has(attribute.name.toLowerCase()),
      )
      .map((attribute) => [attribute.name, attribute.value]),
  );
}

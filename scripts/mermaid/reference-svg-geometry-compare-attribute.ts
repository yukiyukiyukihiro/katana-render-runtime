import type { Element as XmlElement, Node as XmlNode } from "@xmldom/xmldom";
import {
  NUMERIC_TRANSFORM,
  TRANSFORM_TOLERANCE,
} from "./reference-svg-geometry-complete-paint-projected-target";
import {
  attributeMap,
  canonicalAttribute,
  canonicalCss,
  textBearing,
} from "./reference-svg-geometry-prepare-neutral";
export function compareAttributes(
  left: XmlElement,
  right: XmlElement,
  leftIds: Map<string, string>,
  rightIds: Map<string, string>,
  path: string,
  reasons: string[],
  comparePaintAttributes: boolean,
): number {
  let maxDelta = 0;
  const leftAttributes = attributeMap(left, comparePaintAttributes),
    rightAttributes = attributeMap(right, comparePaintAttributes);
  if (leftAttributes.size !== rightAttributes.size) reasons.push(`${path}:attribute-count`);
  for (const [name, leftValue] of leftAttributes) {
    maxDelta = Math.max(
      maxDelta,
      compareAttribute(
        name,
        leftValue,
        rightAttributes.get(name),
        leftIds,
        rightIds,
        path,
        reasons,
        comparePaintAttributes,
      ),
    );
  }
  return maxDelta;
}
function compareAttribute(
  name: string,
  left: string,
  right: string | undefined,
  leftIds: Map<string, string>,
  rightIds: Map<string, string>,
  path: string,
  reasons: string[],
  comparePaintAttributes: boolean,
): number {
  if (right === undefined) {
    reasons.push(`${path}:missing-attribute:${name}`);
    return 0;
  }
  if (name.toLowerCase() === "transform") {
    const delta = compareTransforms(left, right);
    if (delta === null) {
      reasons.push(`${path}:transform`);
      return 0;
    }
    if (delta > TRANSFORM_TOLERANCE) reasons.push(`${path}:transform`);
    return delta;
  }
  if (
    canonicalAttribute(name, left, leftIds, !comparePaintAttributes) !==
    canonicalAttribute(name, right, rightIds, !comparePaintAttributes)
  ) {
    reasons.push(`${path}:attribute:${name}`);
  }
  return 0;
}
export function canonicalChildren(
  element: XmlElement,
  ids: Map<string, string>,
  ignorePaintDeclarations: boolean,
) {
  const children: Array<{ element: XmlElement | null; text: string }> = [];
  for (const node of Array.from(element.childNodes as Iterable<XmlNode>)) {
    if (node.nodeType === 1) {
      children.push({ element: node as XmlElement, text: "" });
      continue;
    }
    if (node.nodeType !== 3 && node.nodeType !== 4) continue;
    const value = node.nodeValue ?? "";
    if (value.trim() === "" && !textBearing(element)) continue;
    children.push({
      element: null,
      text:
        element.localName === "style"
          ? canonicalCss(value, "stylesheet", ids, ignorePaintDeclarations)
          : value,
    });
  }
  return children;
}
function compareTransforms(left: string, right: string): number | null {
  const leftPrefix = left.replace(NUMERIC_TRANSFORM, "#"),
    rightPrefix = right.replace(NUMERIC_TRANSFORM, "#");
  if (leftPrefix !== rightPrefix) return null;
  const leftValues = left.match(NUMERIC_TRANSFORM)?.map(Number) ?? [],
    rightValues = right.match(NUMERIC_TRANSFORM)?.map(Number) ?? [];
  if (leftValues.length !== rightValues.length) return null;
  let maxDelta = 0;
  for (const [index, value] of leftValues.entries()) {
    const other = rightValues.at(index);
    if (other === undefined || !Number.isFinite(value) || !Number.isFinite(other)) return null;
    maxDelta = Math.max(maxDelta, Math.abs(value - other));
  }
  return maxDelta;
}

import type { Element as XmlElement } from "@xmldom/xmldom";
import { canonicalChildren, compareAttributes } from "./reference-svg-geometry-compare-attribute";
import {
  idAliases,
  type NeutralSvgSource,
  parseSvg,
  type SvgGeometryComparison,
} from "./reference-svg-geometry-complete-paint-projected-target";
import { digest } from "./reference-svg-geometry-prepare-neutral";

export {
  assertCompletePaintProjectedTargetSlugs,
  isNeutralGeometryTargetSlug,
  isPaintProjectedReferenceTargetSlug,
  NEUTRAL_GEOMETRY_TARGET_SLUGS,
  NEUTRAL_SVG_GEOMETRY_POLICY,
  type NeutralSvgSource,
  PAINT_PROJECTED_REFERENCE_POLICY,
  PAINT_PROJECTED_REFERENCE_TARGET_SLUGS,
  PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA,
  type SvgGeometryComparison,
} from "./reference-svg-geometry-complete-paint-projected-target";
export { prepareNeutralSvg } from "./reference-svg-geometry-prepare-neutral";
export function compareSvgGeometry(
  left: NeutralSvgSource,
  right: NeutralSvgSource,
): SvgGeometryComparison {
  return compareSvgGeometryInternal(left, right, true);
}
export function compareSvgGeometryForNeutralRaster(
  left: NeutralSvgSource,
  right: NeutralSvgSource,
): SvgGeometryComparison {
  return compareSvgGeometryInternal(left, right, false);
}
function compareSvgGeometryInternal(
  left: NeutralSvgSource,
  right: NeutralSvgSource,
  comparePaintAttributes: boolean,
): SvgGeometryComparison {
  const leftRoot = parseSvg(left.svg);
  const rightRoot = parseSvg(right.svg);
  const reasons: string[] = [];
  const leftIds = idAliases(leftRoot),
    rightIds = idAliases(rightRoot);
  const maxTransformDelta = compareElements(
    leftRoot,
    rightRoot,
    leftIds,
    rightIds,
    "$svg",
    reasons,
    comparePaintAttributes,
  );
  return {
    accepted: reasons.length === 0,
    reasons,
    maxTransformDelta,
    signatureSha256: digest(`${left.signature}\n${right.signature}`),
  };
}
function compareElements(
  left: XmlElement,
  right: XmlElement,
  leftIds: Map<string, string>,
  rightIds: Map<string, string>,
  path: string,
  reasons: string[],
  comparePaintAttributes: boolean,
): number {
  if (left.nodeName !== right.nodeName) reasons.push(`${path}:element-order-or-name`);
  const maxAttributeDelta = compareAttributes(
    left,
    right,
    leftIds,
    rightIds,
    path,
    reasons,
    comparePaintAttributes,
  );
  const maxChildDelta = compareChildren(
    left,
    right,
    leftIds,
    rightIds,
    path,
    reasons,
    comparePaintAttributes,
  );
  return Math.max(maxAttributeDelta, maxChildDelta);
}
function compareChildren(
  left: XmlElement,
  right: XmlElement,
  leftIds: Map<string, string>,
  rightIds: Map<string, string>,
  path: string,
  reasons: string[],
  comparePaintAttributes: boolean,
): number {
  const leftChildren = canonicalChildren(left, leftIds, !comparePaintAttributes),
    rightChildren = canonicalChildren(right, rightIds, !comparePaintAttributes);
  if (leftChildren.length !== rightChildren.length) reasons.push(`${path}:child-count`);
  let maxDelta = 0;
  for (const [index, child] of leftChildren.entries()) {
    const other = rightChildren.at(index);
    maxDelta = Math.max(
      maxDelta,
      compareChild(
        child,
        other,
        leftIds,
        rightIds,
        `${path}/${index}`,
        reasons,
        comparePaintAttributes,
      ),
    );
  }
  return maxDelta;
}
function compareChild(
  child: { element: XmlElement | null; text: string },
  other: { element: XmlElement | null; text: string } | undefined,
  leftIds: Map<string, string>,
  rightIds: Map<string, string>,
  path: string,
  reasons: string[],
  comparePaintAttributes: boolean,
): number {
  if (other === undefined) return 0;
  if (child.element === null || other.element === null) {
    if (child.text !== other.text) reasons.push(`${path}:text-content`);
    return 0;
  }
  return compareElements(
    child.element,
    other.element,
    leftIds,
    rightIds,
    path,
    reasons,
    comparePaintAttributes,
  );
}

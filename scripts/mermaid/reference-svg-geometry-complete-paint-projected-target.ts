import { DOMParser, type Element as XmlElement } from "@xmldom/xmldom";
export const NEUTRAL_SVG_GEOMETRY_POLICY = "neutral-svg-geometry-v1";
export const PAINT_PROJECTED_REFERENCE_POLICY = "raw-svg-geometry-candidate-computed-paint-v1";
export const PAINT_PROJECTED_REFERENCE_TARGET_SLUGS = [
  "08-01-c4-context-simple",
  "08-02-c4-context-full",
  "08-03-c4-container",
  "08-04-c4-component",
  "08-05-c4-dynamic",
  "08-06-c4-deployment",
  "22-01-tree-view-simple",
  "22-02-tree-view-file-system",
] as const;
export const PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA = [
  "08-01-c4",
  "08-02-c4",
  "08-03-c4",
  "08-04-c4",
  "08-05-c4",
  "08-06-c4",
  "22-01-tree-view-beta",
  "22-02-tree-view-beta",
] as const;
const PAINT_PROJECTED_TARGET_SET = new Set<string>([
  ...PAINT_PROJECTED_REFERENCE_TARGET_SLUGS,
  ...PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA,
]);
export const NEUTRAL_GEOMETRY_TARGET_SLUGS = PAINT_PROJECTED_REFERENCE_TARGET_SLUGS;
export const PAINT_PROPERTIES = new Set([
  "color",
  "fill",
  "flood-color",
  "lighting-color",
  "stop-color",
  "stroke",
]);
export const NUMERIC_TRANSFORM = /[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:e[-+]?\d+)?/gi;
export const TRANSFORM_TOLERANCE = 0.00001;
export const CSS_FUNCTION = /^(rgba?|hsla?)\((.*)\)$/i;
export interface SvgGeometryComparison {
  accepted: boolean;
  reasons: string[];
  maxTransformDelta: number;
  signatureSha256: string;
}
export interface NeutralSvgSource {
  svg: string;
  signature: string;
  signatureSha256: string;
}
export function isNeutralGeometryTargetSlug(slug: string): boolean {
  return PAINT_PROJECTED_TARGET_SET.has(slug);
}
export const isPaintProjectedReferenceTargetSlug = isNeutralGeometryTargetSlug;
export function assertCompletePaintProjectedTargetSlugs(
  pairCount: number,
  slugs: readonly string[],
): void {
  if (new Set(slugs).size !== slugs.length) {
    throw new Error("Paint projection target slugs are duplicated");
  }
  if (pairCount !== 59 && pairCount !== 58) return;
  const expected =
    pairCount === 58
      ? PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA
      : PAINT_PROJECTED_REFERENCE_TARGET_SLUGS;
  if (slugs.length !== expected.length || expected.some((slug) => !slugs.includes(slug))) {
    throw new Error(
      "Full language comparison requires all eight paint-projected C4 and TreeView targets",
    );
  }
}
export function parseSvg(source: string): XmlElement {
  const document = new DOMParser({
    onError: (level, message) => {
      throw new Error(`Neutral geometry SVG parse ${level}: ${message}`);
    },
  }).parseFromString(source, "image/svg+xml");
  const root = document.documentElement;
  if (
    document.doctype !== null ||
    root === null ||
    root.localName !== "svg" ||
    root.namespaceURI !== "http://www.w3.org/2000/svg" ||
    document.getElementsByTagName("parsererror").length > 0
  ) {
    throw new Error("Neutral geometry requires one well-formed SVG root");
  }
  return root;
}
export function idAliases(root: XmlElement): Map<string, string> {
  const aliases = new Map<string, string>();
  const elements = [root, ...Array.from(root.getElementsByTagName("*"))];
  for (const [index, element] of elements.entries()) {
    const id = element.getAttribute("id");
    if (typeof id === "string" && id !== "") aliases.set(id, `krr-id-${index}`);
  }
  return aliases;
}
export function assertSvgNeutralizable(root: XmlElement) {
  for (const element of [root, ...Array.from(root.getElementsByTagName("*"))]) {
    if (element.localName === "foreignObject" || element.localName === "image") {
      throw new Error(`Neutral geometry does not support SVG ${element.localName}`);
    }
  }
}

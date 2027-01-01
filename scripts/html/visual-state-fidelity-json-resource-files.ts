import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import {
  type ChromeFontIdentityCapture,
  type ChromeFontObservation,
  type ChromeSelectedFont,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
export function jsonSelectedFonts(value: JsonValue | undefined): ChromeSelectedFont[] {
  if (!Array.isArray(value)) throw new Error("Chrome font identity observations are missing");
  return value.map((font) => {
    const row = jsonRecord(font, "Chrome selected font");
    if (
      typeof row.familyName !== "string" ||
      typeof row.postScriptName !== "string" ||
      typeof row.glyphCount !== "number" ||
      typeof row.isCustomFont !== "boolean"
    )
      throw new Error("Chrome selected font is incomplete");
    return {
      familyName: row.familyName,
      postScriptName: row.postScriptName,
      glyphCount: row.glyphCount,
      isCustomFont: row.isCustomFont,
    };
  });
}
export function jsonResourceFiles(
  value: JsonValue | undefined,
): ChromeFontIdentityCapture["resourceFiles"] {
  if (!Array.isArray(value)) throw new Error("Chrome resource file observations are missing");
  return value.map((resource) => {
    const row = jsonRecord(resource, "Chrome resource body");
    if (
      typeof row.url !== "string" ||
      typeof row.bodyPath !== "string" ||
      typeof row.bytesSha256 !== "string" ||
      row.loaded !== true
    )
      throw new Error("Chrome resource body is incomplete");
    return {
      url: row.url,
      bodyPath: path.resolve(row.bodyPath),
      bytesSha256: row.bytesSha256,
    };
  });
}
export function fontObservationJson(observation: ChromeFontObservation): JsonValue {
  return {
    status: observation.unknownReasons.length === 0 ? "observed" : "unknown",
    selectedFonts: observation.selectedFonts as unknown as JsonValue,
    unknownReasons: observation.unknownReasons,
  };
}
interface ChromeFontDomNode {
  nodeId: number;
  nodeType: number;
  children?: ChromeFontDomNode[];
  shadowRoots?: ChromeFontDomNode[];
  pseudoElements?: ChromeFontDomNode[];
  contentDocument?: ChromeFontDomNode;
  templateContent?: ChromeFontDomNode;
}
export function chromeFontTextNodeIds(root: ChromeFontDomNode): number[] {
  const pending = [root];
  const visited = new Set<number>();
  const textNodes: number[] = [];
  while (pending.length > 0) {
    const node = pending.pop();
    if (!node || visited.has(node.nodeId)) continue;
    visited.add(node.nodeId);
    if (node.nodeType === 3) {
      if (!Number.isSafeInteger(node.nodeId) || node.nodeId <= 0)
        throw new Error("Chrome text node has no live DOM identity");
      textNodes.push(node.nodeId);
    }
    pending.push(...chromeFontDescendants(node));
  }
  return textNodes.sort((left, right) => left - right);
}
function chromeFontDescendants(node: ChromeFontDomNode): ChromeFontDomNode[] {
  return [
    ...(node.children ?? []),
    ...(node.shadowRoots ?? []),
    ...(node.pseudoElements ?? []),
    ...(node.contentDocument ? [node.contentDocument] : []),
    ...(node.templateContent ? [node.templateContent] : []),
  ];
}
export function accumulateChromeFont(
  selected: Map<string, ChromeSelectedFont>,
  font: ChromeSelectedFont,
): string | undefined {
  if (
    !font.familyName ||
    !font.postScriptName ||
    !Number.isSafeInteger(font.glyphCount) ||
    font.glyphCount < 0
  )
    return "CDP returned an incomplete selected-font identity";
  const key = JSON.stringify([font.familyName, font.postScriptName, font.isCustomFont]);
  const glyphCount = (selected.get(key)?.glyphCount ?? 0) + font.glyphCount;
  if (!Number.isSafeInteger(glyphCount))
    return "CDP selected-font glyph count exceeds a safe integer";
  selected.set(key, { ...font, glyphCount });
  return undefined;
}

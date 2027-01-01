import { assertOnlyKeys } from "./dynamic-fidelity-capture-krr-state";
import {
  assertDetailedPointerTrace,
  assertNavigationLink,
} from "./dynamic-fidelity-navigation-link";
import { requireJsonArray, stableJson } from "./dynamic-fidelity-stable-json";
import type { JsonValue } from "./dynamic-state";
export function assertAllNavigationCaptures(
  evidence: Record<string, JsonValue>,
  operationSteps: JsonValue[],
  sourceSha256?: string,
): void {
  assertOnlyKeys(
    evidence,
    [
      "schema",
      "kind",
      "status",
      "sourceSha256Before",
      "sourceSha256After",
      "preFrame",
      "postFrame",
      "target",
      "state",
      "steps",
      "delivery",
      "links",
    ],
    "all-TOC operation evidence",
  );
  if (evidence.status !== "observed")
    throw new Error("All-TOC operation evidence must be observed");
  const destinations = ["#a", "#b", "#c"];
  const links = requireJsonArray(evidence.links, "navigation link trace");
  if (sourceSha256 === undefined || links.length !== destinations.length)
    throw new Error("All-TOC operation is missing ordered per-link capture evidence");
  const captures = new Set<string>();
  const targetNodeIds = new Set<number>();
  let previousHash = "";
  const allPointerSteps: JsonValue[] = [];
  for (const [index, value] of links.entries()) {
    const checked = assertNavigationLink(value, destinations[index], previousHash, sourceSha256);
    if (targetNodeIds.has(checked.targetNodeId))
      throw new Error("TOC link traces reused an actual target node");
    targetNodeIds.add(checked.targetNodeId);
    allPointerSteps.push(...checked.pointerTrace);
    if (captures.has(checked.capturePath))
      throw new Error("TOC link capture paths must be distinct physical files");
    captures.add(checked.capturePath);
    previousHash = checked.destination;
  }
  assertDetailedPointerTrace(operationSteps);
  if (stableJson(allPointerSteps) !== stableJson(operationSteps))
    throw new Error("All-TOC operation steps differ from per-link pointer traces");
}

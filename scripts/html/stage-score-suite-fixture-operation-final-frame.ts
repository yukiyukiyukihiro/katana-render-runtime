import type { JsonObject } from "./stage-score-suite-fixture-navigation-link-fixtures";
export function operationFinalFrame(evidence: JsonObject): { generation: number; scrollY: number } {
  const value = evidence.postFrame;
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error("operation fixture is missing its final frame");
  const frame = value as JsonObject;
  if (typeof frame.generation !== "number" || typeof frame.scrollY !== "number")
    throw new Error("operation fixture has an invalid final frame");
  return { generation: frame.generation, scrollY: frame.scrollY };
}

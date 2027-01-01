import type { JsonValue } from "./dynamic-state";
export function pointerValid(value: JsonValue | undefined, width: number, height: number): boolean {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  return (
    typeof value.x === "number" &&
    Number.isFinite(value.x) &&
    typeof value.y === "number" &&
    Number.isFinite(value.y) &&
    value.x >= 0 &&
    value.x < width &&
    value.y >= 0 &&
    value.y < height
  );
}

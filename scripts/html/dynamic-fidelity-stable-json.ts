import { type DynamicViewport, isJsonRecord } from "./dynamic-fidelity-capture-krr-state";
import type { JsonValue } from "./dynamic-state";
export function assertDynamicCaptureIdentity(
  report: Record<string, JsonValue>,
  expected: {
    conditionId: string;
    caseId: string;
    state: string;
    operationKind: string;
    nonce: string;
    sourceSha256: string;
    binarySha256: string;
    viewport: DynamicViewport & { scale: number };
    targetSelector?: string;
  },
): void {
  if (
    report.schema !== "krr-html84-raw-condition-v1" ||
    report.executionNonce !== expected.nonce ||
    report.conditionId !== expected.conditionId ||
    report.caseId !== expected.caseId ||
    report.boundaryState !== expected.state ||
    report.operationKind !== expected.operationKind ||
    report.htmlSha256 !== expected.sourceSha256 ||
    report.binarySha256 !== expected.binarySha256
  ) {
    throw new Error(`Catalog capture identity mismatch: ${expected.conditionId}`);
  }
}
export function requireJsonRecord(
  value: JsonValue | undefined,
  name: string,
): Record<string, JsonValue> {
  if (value === undefined || !isJsonRecord(value)) throw new Error(`Invalid ${name}`);
  return value;
}
export function requireJsonValue(value: JsonValue | undefined, name: string): JsonValue {
  if (value === undefined) throw new Error(`Missing ${name}`);
  return value;
}
export function requireJsonArray(value: JsonValue | undefined, name: string): JsonValue[] {
  if (!Array.isArray(value) || value.some((entry) => !isJsonRecord(entry)))
    throw new Error(`Unknown or invalid ${name}`);
  return value;
}
export function assertPointerTrace(steps: JsonValue[]): void {
  const dispatches = steps.filter(
    (step) => isJsonRecord(step) && ["move", "down", "up"].includes(String(step.kind)),
  );
  if (
    dispatches.length < 3 ||
    dispatches.length % 3 !== 0 ||
    dispatches.some(
      (step) =>
        !isJsonRecord(step) ||
        !positiveInteger(step.targetNodeId) ||
        typeof step.x !== "number" ||
        !Number.isFinite(step.x) ||
        typeof step.y !== "number" ||
        !Number.isFinite(step.y),
    )
  )
    throw new Error("Pointer dispatch trace is incomplete");
  for (let index = 0; index < dispatches.length; index += 3) {
    const group = dispatches.slice(index, index + 3);
    if (!group.every(isJsonRecord)) throw new Error("Pointer dispatch group is invalid");
    const [move, down, up] = group;
    if (
      move?.kind !== "move" ||
      down?.kind !== "down" ||
      up?.kind !== "up" ||
      move.targetNodeId !== down.targetNodeId ||
      move.targetNodeId !== up.targetNodeId ||
      move.x !== down.x ||
      move.x !== up.x ||
      move.y !== down.y ||
      move.y !== up.y
    )
      throw new Error("Pointer dispatch trace target/order/coordinates differ");
  }
}
export function stableJson(value: JsonValue): string {
  if (Array.isArray(value)) return `[${value.map(stableJson).join(",")}]`;
  if (typeof value === "object" && value !== null)
    return `{${Object.entries(value)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, item]) => `${JSON.stringify(key)}:${stableJson(item)}`)
      .join(",")}}`;
  return JSON.stringify(value) ?? "null";
}
export function sameViewportRecord(
  value: JsonValue | undefined,
  expected: DynamicViewport & { scale: number },
): boolean {
  return (
    value !== undefined &&
    isJsonRecord(value) &&
    value.width === expected.width &&
    value.height === expected.height &&
    value.scale === expected.scale
  );
}
export function requireText(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`Invalid ${name}`);
  return value;
}
export function positiveInteger(value: JsonValue | undefined): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}
export function positiveNumber(value: JsonValue | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value) && value > 0;
}
export function nonNegativeNumber(value: JsonValue | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0;
}

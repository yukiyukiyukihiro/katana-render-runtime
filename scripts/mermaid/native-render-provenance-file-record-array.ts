import type { JsonValue } from "./mermaid-pair-manifest";
import type { FileRecord } from "./native-build-receipt";
import { record, stringField } from "./native-render-provenance-row";
export function fileRecordArray(value: JsonValue | undefined, label: string): FileRecord[] {
  if (!Array.isArray(value)) throw new Error(`Invalid native render ${label}`);
  return value.map((entry) => {
    const item = record(entry, label);
    return {
      path: stringField(item, "path"),
      sha256: stringField(item, "sha256"),
      size: numberField(item, "size"),
    };
  });
}
export function nullableJsonValue(value: JsonValue | undefined): JsonValue | null {
  if (value === null) return null;
  if (value === undefined) throw new Error("Missing native render JSON value");
  return value;
}
export function numberField(value: { [key: string]: JsonValue }, key: string): number {
  const field = value[key];
  if (typeof field !== "number" || !Number.isSafeInteger(field) || field < 0) {
    throw new Error(`Invalid native render field: ${key}`);
  }
  return field;
}
export function nullableNumber(value: { [key: string]: JsonValue }, key: string): number | null {
  const field = value[key];
  if (field !== null && (typeof field !== "number" || !Number.isSafeInteger(field))) {
    throw new Error(`Invalid native render field: ${key}`);
  }
  return field;
}
export function nullableString(value: { [key: string]: JsonValue }, key: string): string | null {
  const field = value[key];
  if (field !== null && typeof field !== "string") {
    throw new Error(`Invalid native render field: ${key}`);
  }
  return field;
}

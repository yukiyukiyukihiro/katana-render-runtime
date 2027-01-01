import fs from "node:fs";
import { fileSha256, type JsonValue } from "./mermaid-pair-manifest";
import { canonicalRegularFile, type FileRecord } from "./native-build-receipt";
import { isSha256 } from "./native-render-provenance-argv";
import { record } from "./native-render-provenance-row";
export function defaultRenderInputOptions(input: { [key: string]: JsonValue }): boolean {
  const config = record(input.config, "RenderInput config");
  const context = record(input.context, "RenderInput context");
  const policy = record(input.policy, "RenderInput policy");
  return (
    config.vendor_config === null &&
    context.document_id === null &&
    context.theme === null &&
    context.theme_fingerprint === null &&
    policy.background === null &&
    policy.cache_profile === null &&
    policy.max_height === null &&
    policy.max_width === null &&
    policy.padding === null
  );
}
export function cliFileRecord(
  value: JsonValue | undefined,
  label: string,
  expectedPath: string,
): FileRecord {
  const item = record(value, label);
  const file = {
    path: scalarString(item.path, `${label} path`),
    sha256: scalarString(item.sha256, `${label} SHA`),
    size: scalarNumber(item.size, `${label} size`),
  };
  if (!isSha256(file.sha256)) throw new Error(`Invalid ${label} SHA`);
  if (file.path !== expectedPath) throw new Error(`${label} path differs from the owned attempt`);
  canonicalRegularFile(file.path, label);
  if (fs.statSync(file.path).size !== file.size || fileSha256(file.path) !== file.sha256) {
    throw new Error(`${label} bytes differ from CLI attestation`);
  }
  return file;
}
export function sameCliFileRecord(left: FileRecord, right: FileRecord): boolean {
  return left.path === right.path && left.sha256 === right.sha256 && left.size === right.size;
}
export function sameJsonValue(left: JsonValue, right: JsonValue): boolean {
  if (left === right) return true;
  if (Array.isArray(left) && Array.isArray(right)) {
    return (
      left.length === right.length &&
      left.every((item, index) => {
        const other = right[index];
        return other !== undefined && sameJsonValue(item, other);
      })
    );
  }
  if (!isJsonRecord(left) || !isJsonRecord(right)) {
    return false;
  }
  const leftKeys = Object.keys(left).sort();
  const rightKeys = Object.keys(right).sort();
  return (
    leftKeys.length === rightKeys.length &&
    leftKeys.every((key, index) => {
      const leftValue = left[key];
      const rightValue = right[key];
      return (
        key === rightKeys[index] &&
        leftValue !== undefined &&
        rightValue !== undefined &&
        sameJsonValue(leftValue, rightValue)
      );
    })
  );
}
function isJsonRecord(value: JsonValue | undefined): value is { [key: string]: JsonValue } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function scalarString(value: JsonValue | undefined, label: string): string {
  if (typeof value !== "string") throw new Error(`Invalid native render field: ${label}`);
  return value;
}
export function scalarNumber(value: JsonValue | undefined, label: string): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) {
    throw new Error(`Invalid native render field: ${label}`);
  }
  return value;
}

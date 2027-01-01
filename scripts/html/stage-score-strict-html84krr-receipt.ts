import fs from "node:fs";
import path from "node:path";
import { validateFontProvenance } from "./coretext-font-provenance";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { type Html84ConditionIdentity, strictText } from "./stage-score-html84condition-identity";
export function assertStrictHtml84KrrReceipt(
  reportPathValue: string,
  reportSha256: string,
  expected: Html84ConditionIdentity,
): { capturePath: string; captureSha256: string; state: JsonValue; executionNonce: string } {
  const reportPath = strictPath(reportPathValue, "KRR raw condition report");
  if (sha256File(reportPath) !== reportSha256)
    throw new Error("KRR raw condition report SHA differs");
  const report = strictRecord(
    JSON.parse(fs.readFileSync(reportPath, "utf8")),
    "KRR raw condition report",
  );
  const nonce = strictText(report.executionNonce, "KRR execution nonce");
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(nonce))
    throw new Error("KRR execution nonce is not a UUID v4");
  const capture = readKrrDynamicCapture(reportPath, {
    ...expected,
    nonce,
  });
  if (capture.status !== "observed")
    throw new Error(`KRR raw condition is unknown: ${expected.conditionId}`);
  return {
    capturePath: capture.capturePath,
    captureSha256: capture.captureSha256,
    state: capture.stateValue,
    executionNonce: capture.executionNonce,
  };
}
export function sameViewport(left: JsonValue | undefined, right: JsonValue | undefined): boolean {
  if (!record(left) || !record(right)) return false;
  return left.width === right.width && left.height === right.height && left.scale === right.scale;
}
export function assertStrictReceiptResourceProvenance(value: JsonValue | undefined): void {
  const inventory = strictRecord(value, "resource provenance");
  assertOnlyStrictKeys(inventory, ["inventoryComplete", "requests"], "resource inventory");
  if (inventory.inventoryComplete !== true) throw new Error("resource inventory is incomplete");
  const requests = strictArray(inventory.requests, "resource requests");
  for (const request of requests) {
    assertOnlyStrictKeys(request, ["url", "bodyPath", "bytesSha256", "loaded"], "resource request");
    const bodyPath = strictPath(
      strictText(request.bodyPath, "resource body path"),
      "resource body",
    );
    if (
      strictText(request.url, "resource URL").length === 0 ||
      request.loaded !== true ||
      sha256File(bodyPath) !== strictText(request.bytesSha256, "resource body SHA")
    )
      throw new Error("resource body identity is not physically verified");
  }
}
export function assertStrictReceiptFontProvenance(value: JsonValue | undefined): void {
  const faces = validateFontProvenance(value);
  for (const face of faces) {
    strictPath(face.filePath, "font file");
    if (face.scope === "node" && positiveNumber(face.selectedNodeId, "selected font node") <= 0)
      throw new Error("selected font node identity is invalid");
  }
}
export function assertOnlyStrictKeys(
  value: { [key: string]: JsonValue },
  keys: string[],
  name: string,
): void {
  const unknown = Object.keys(value).filter((key) => !keys.includes(key));
  if (unknown.length > 0) throw new Error(`unknown ${name} fields: ${unknown.join(", ")}`);
}
export function strictPath(value: JsonValue | undefined, name: string): string {
  const file = path.resolve(strictText(value, name));
  if (!fs.existsSync(file) || fs.lstatSync(file).isSymbolicLink() || hasSymlinkAncestor(file))
    throw new Error(`${name} is missing or symlinked: ${file}`);
  return file;
}
function hasSymlinkAncestor(file: string): boolean {
  let current = path.dirname(file);
  while (current !== path.dirname(current)) {
    if (fs.existsSync(current) && fs.lstatSync(current).isSymbolicLink()) return true;
    current = path.dirname(current);
  }
  return false;
}
export function strictJsonValue(value: JsonValue | undefined, name: string): JsonValue {
  if (value === undefined) throw new Error(`missing ${name}`);
  return value;
}
export function strictRecord(
  value: JsonValue | undefined,
  name: string,
): { [key: string]: JsonValue } {
  if (!record(value)) throw new Error(`invalid ${name}`);
  return value;
}
export function strictArray(
  value: JsonValue | undefined,
  name: string,
): Array<{ [key: string]: JsonValue }> {
  if (!Array.isArray(value) || value.some((item) => !record(item)))
    throw new Error(`invalid ${name}`);
  return value as Array<{ [key: string]: JsonValue }>;
}
export function record(value: JsonValue | undefined): value is { [key: string]: JsonValue } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function finite(value: JsonValue | undefined, name: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error(`invalid ${name}`);
  return value;
}
export function positiveNumber(value: JsonValue | undefined, name: string): number {
  const result = finite(value, name);
  if (result <= 0) throw new Error(`invalid ${name}`);
  return result;
}

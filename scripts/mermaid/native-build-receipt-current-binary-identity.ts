import fs from "node:fs";
import { type JsonValue, parseJsonValue } from "./mermaid-pair-manifest";
import { decimalString } from "./native-build-receipt-artifact-envelope";
import { validateCapacityReport } from "./native-build-receipt-capacity-report";
import {
  type FileRecord,
  fileRecord,
  integerValue,
  objectValue,
  stringValue,
} from "./native-build-receipt-summary";
export function sameJsonValue(left: JsonValue | undefined, right: JsonValue | undefined): boolean {
  if (left === right) return true;
  if (left === undefined || right === undefined) return false;
  if (Array.isArray(left) && Array.isArray(right)) {
    return (
      left.length === right.length &&
      left.every((value, index) => sameJsonValue(value, right[index]))
    );
  }
  if (!isRecord(left) || !isRecord(right)) return false;
  const leftKeys = Object.keys(left).sort();
  const rightKeys = Object.keys(right).sort();
  return (
    leftKeys.length === rightKeys.length &&
    leftKeys.every((key, index) => key === rightKeys[index] && sameJsonValue(left[key], right[key]))
  );
}
export function isRecord(value: JsonValue | undefined): value is { [key: string]: JsonValue } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function validateBinaryProvenance(
  value: JsonValue | undefined,
  binary: FileRecord,
  workingDirectory: string,
  buildStdout: FileRecord,
  buildStderr: FileRecord,
) {
  const record = objectValue(value, "binary provenance");
  const before = nullableIdentityRecord(record.binaryBefore, "pre-build binary identity");
  const after = identityRecord(record.binaryAfter, "post-build binary identity");
  if (
    after.path !== binary.path ||
    after.sha256 !== binary.sha256 ||
    after.size !== binary.size ||
    (before !== null && before.path !== binary.path)
  ) {
    throw new Error("Native binary provenance does not prove a fresh compiler output");
  }
  verifyCurrentBinaryIdentity(after);
  validateCapacityReport(record.guard, "binary guard report", workingDirectory);
  const guard = objectValue(record.guard, "binary guard report");
  const rawGuard = objectValue(record.rawGuard, "raw binary guard report");
  const loggedGuard = readBuildGuard(buildStdout, buildStderr);
  if (!sameJsonValue(rawGuard, loggedGuard)) {
    throw new Error("Raw binary guard report differs from the owned build logs");
  }
  const normalizedGuard: { [key: string]: JsonValue } = { ...rawGuard };
  if (!Object.hasOwn(rawGuard, "metric_available")) normalizedGuard.metric_available = true;
  if (!sameJsonValue(guard, normalizedGuard)) {
    throw new Error("Normalized binary guard report differs from its raw trace");
  }
  if (
    stringValue(guard.cleanup_status, "binary guard cleanup status") !== "not-needed" ||
    !Array.isArray(guard.removed) ||
    guard.removed.length !== 0
  ) {
    throw new Error("Native build capacity guard did not preserve target artifacts");
  }
}
function readBuildGuard(stdout: FileRecord, stderr: FileRecord): { [key: string]: JsonValue } {
  const ansiCsi = new RegExp(`${String.fromCharCode(27)}\\[[0-9;]*[A-Za-z]`, "g");
  const streams = [stdout, stderr].map((record) =>
    fs.readFileSync(record.path, "utf8").replace(ansiCsi, ""),
  );
  const reports: { [key: string]: JsonValue }[] = [];
  for (const line of streams.join("\n").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("{")) continue;
    try {
      const parsed = objectValue(
        parseJsonValue(trimmed, "build capacity guard trace"),
        "build capacity guard trace",
      );
      if (Object.hasOwn(parsed, "cleanup_status")) reports.push(parsed);
    } catch {}
  }
  if (reports.length !== 1) {
    throw new Error("Owned build logs do not contain exactly one capacity guard report");
  }
  const report = reports[0];
  if (report === undefined) throw new Error("Owned build capacity guard report is missing");
  return report;
}
export interface BinaryIdentity extends FileRecord {
  device: number;
  inode: number;
  mtimeNs: string;
  ctimeNs: string;
}
export function identityRecord(value: JsonValue | undefined, label: string): BinaryIdentity {
  const record = objectValue(value, label);
  return {
    ...fileRecord(record, label),
    device: integerValue(record.device, `${label} device`),
    inode: integerValue(record.inode, `${label} inode`),
    mtimeNs: decimalString(record.mtimeNs, `${label} mtime`),
    ctimeNs: decimalString(record.ctimeNs, `${label} ctime`),
  };
}
function nullableIdentityRecord(
  value: JsonValue | undefined,
  label: string,
): BinaryIdentity | null {
  if (value === null) return null;
  return identityRecord(value, label);
}
export function verifyCurrentBinaryIdentity(identity: BinaryIdentity) {
  const stats = fs.statSync(identity.path, { bigint: true });
  if (
    stats.dev !== BigInt(identity.device) ||
    stats.ino !== BigInt(identity.inode) ||
    stats.mtimeNs !== BigInt(identity.mtimeNs) ||
    stats.ctimeNs !== BigInt(identity.ctimeNs)
  ) {
    throw new Error("Native binary identity changed after its build receipt was written");
  }
}
export function fileRecordArray(value: JsonValue | undefined, label: string): FileRecord[] {
  if (!Array.isArray(value)) throw new Error(`Invalid ${label}`);
  return value.map((item) => fileRecord(item, label));
}

import fs from "node:fs";
import path from "node:path";
import { fileSha256, type JsonValue } from "./mermaid-pair-manifest";
export interface NativeBuildReceiptSummary {
  receiptPath: string;
  receiptSha256: string;
  sourceManifestPath: string;
  sourceManifestSha256: string;
  sourceDigest: string;
  sourceFileCount: number;
  sourceFiles: FileRecord[];
  binaryPath: string;
  binarySha256: string;
  cargoLockPath: string;
  cargoLockSha256: string;
  runtimeAssetPins: FileRecord[];
}
export interface FileRecord {
  path: string;
  sha256: string;
  size: number;
}
export function fileRecord(value: JsonValue | undefined, label: string): FileRecord {
  const record = objectValue(value, label);
  return {
    path: stringValue(record.path, `${label} path`),
    sha256: shaField(record.sha256, `${label} SHA`),
    size: integerValue(record.size, `${label} size`),
  };
}
export function objectValue(
  value: JsonValue | undefined,
  label: string,
): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`Invalid ${label}`);
  }
  return value;
}
export function stringValue(value: JsonValue | undefined, label: string): string {
  if (typeof value !== "string") throw new Error(`Invalid ${label}`);
  return value;
}
export function shaField(value: JsonValue | undefined, label: string): string {
  const result = stringValue(value, label);
  if (!/^[a-f0-9]{64}$/.test(result)) throw new Error(`Invalid ${label}`);
  return result;
}
export function integerValue(value: JsonValue | undefined, label: string): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) {
    throw new Error(`Invalid ${label}`);
  }
  return value;
}
export function verifyFileRecord(item: FileRecord, label: string) {
  const actualPath = canonicalRegularFile(item.path, label);
  if (actualPath !== item.path || fileSha256(actualPath) !== item.sha256) {
    throw new Error(`${label} changed after its receipt was written`);
  }
  if (fs.statSync(actualPath).size !== item.size) {
    throw new Error(`${label} size changed after its receipt was written`);
  }
}
export function canonicalRegularFile(filePath: string, label: string): string {
  if (!path.isAbsolute(filePath) || path.resolve(filePath) !== filePath) {
    throw new Error(`${label} path is not absolute and canonical`);
  }
  const stats = fs.lstatSync(filePath);
  if (!stats.isFile() || !isCanonicalFileName(filePath, stats.nlink)) {
    throw new Error(`${label} is not a canonical regular file`);
  }
  return filePath;
}
function isCanonicalFileName(filePath: string, linkCount: number): boolean {
  if (fs.realpathSync(filePath) === filePath) return true;
  if (process.platform !== "darwin" || linkCount < 2) return false;
  // Bun は macOS で同じ inode を指す別のハードリンク名を返すことがある。
  const parent = path.dirname(filePath);
  return (
    fs.realpathSync(parent) === parent && fs.readdirSync(parent).includes(path.basename(filePath))
  );
}

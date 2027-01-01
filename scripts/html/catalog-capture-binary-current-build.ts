import fs from "node:fs";
import path from "node:path";
import { sha256File } from "./reference-capture";
export interface CatalogBinaryProofRef {
  path: string;
  sha256: string;
}
export interface CatalogCurrentBuild {
  path: string;
  sha256: string;
  source: string;
  binarySha256: string;
}
interface ClosureFile {
  path: string;
  sha256: string;
  payloadPath: string;
}
export function closureRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error("catalog closure record is invalid");
  return value as Record<string, unknown>;
}
export function closureFiles(value: unknown): Map<string, ClosureFile> {
  if (!Array.isArray(value) || value.length < 4 || value.length > 5)
    throw new Error("catalog closure file count differs");
  const files = new Map<string, ClosureFile>();
  for (const item of value) {
    const row = closureRecord(item);
    if (
      Object.keys(row).sort().join(",") !== "path,payloadPath,sha256" ||
      typeof row.path !== "string" ||
      !(path.posix.isAbsolute(row.path) || path.win32.isAbsolute(row.path)) ||
      typeof row.sha256 !== "string" ||
      !/^[a-f0-9]{64}$/u.test(row.sha256) ||
      typeof row.payloadPath !== "string" ||
      !path.isAbsolute(row.payloadPath) ||
      files.has(row.path)
    )
      throw new Error("catalog closure file pin is invalid");
    files.set(row.path, { path: row.path, sha256: row.sha256, payloadPath: row.payloadPath });
  }
  return files;
}
export type BinaryFileResolver = (logicalPath: string, sha256: string) => string;
export function liveBinaryFile(logicalPath: string, sha256: string): string {
  if (fs.realpathSync(logicalPath) !== logicalPath || sha256File(logicalPath) !== sha256)
    throw new Error("catalog binary file differs");
  return logicalPath;
}
export const CATALOG_CAPTURE_SCHEMA = "krr-html84-catalog-captures-v2";

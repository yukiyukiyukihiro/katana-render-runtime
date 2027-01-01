import { fileSha256 } from "../mermaid/mermaid-pair-manifest";
import {
  canonicalRegularFile,
  type FileRecord,
  parseSourceManifest,
  verifyFileRecord,
} from "../mermaid/native-build-receipt";
import type { CatalogCaptureProducerContext } from "./catalog-capture-producer-context-font-environment";
import { isFontEnvironment, isTools } from "./catalog-capture-producer-context-tools";

export type {
  CatalogCaptureProducerContext,
  FontEnvironment,
} from "./catalog-capture-producer-context-font-environment";
export {
  captureCatalogProducerContext,
  captureFontEnvironment,
  isFontEnvironment,
} from "./catalog-capture-producer-context-tools";
export function assertCatalogProducerContext(value: unknown): CatalogCaptureProducerContext {
  if (!isContext(value)) throw new Error("invalid catalog capture producer context");
  canonicalRegularFile(value.sourceManifest.path, "catalog source manifest");
  if (fileSha256(value.sourceManifest.path) !== value.sourceManifest.sha256)
    throw new Error("catalog source manifest SHA differs");
  const parsed = parseSourceManifest(value.sourceManifest.path);
  if (parsed.digest !== value.sourceManifest.digest)
    throw new Error("catalog source manifest identity differs");
  for (const file of value.playwrightFiles) verifyFileRecord(file, "Playwright file");
  return value;
}
export function sameCatalogProducerContext(leftValue: unknown, rightValue: unknown): boolean {
  return catalogProducerContextChanges(leftValue, rightValue).length === 0;
}
export function catalogProducerContextChanges(leftValue: unknown, rightValue: unknown): string[] {
  const left = assertCatalogProducerContext(leftValue);
  const right = assertCatalogProducerContext(rightValue);
  const changes: string[] = [];
  if (
    left.sourceManifest.sha256 !== right.sourceManifest.sha256 ||
    left.sourceManifest.digest !== right.sourceManifest.digest
  )
    changes.push("sourceManifest");
  for (const name of ["tools", "playwrightFiles", "os", "fontEnvironment"] as const) {
    if (JSON.stringify(left[name]) !== JSON.stringify(right[name])) changes.push(name);
  }
  return changes;
}
function isContext(value: unknown): value is CatalogCaptureProducerContext {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  const source = record.sourceManifest as Record<string, unknown> | null;
  const osInfo = record.os as Record<string, unknown> | null;
  return (
    record.schema === "krr-html84-capture-producer-context-v1" &&
    (record.role === "before" || record.role === "after") &&
    typeof record.sourceManifest === "object" &&
    source !== null &&
    typeof source?.path === "string" &&
    /^[0-9a-f]{64}$/.test(String(source.sha256)) &&
    /^[0-9a-f]{64}$/.test(String(source.digest)) &&
    isTools(record.tools) &&
    Array.isArray(record.playwrightFiles) &&
    record.playwrightFiles.every(isFileRecord) &&
    osInfo !== null &&
    typeof osInfo?.release === "string" &&
    typeof osInfo?.version === "string" &&
    isFontEnvironment(record.fontEnvironment)
  );
}
function isFileRecord(value: unknown): value is FileRecord {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.path === "string" &&
    /^[0-9a-f]{64}$/.test(String(record.sha256)) &&
    typeof record.size === "number" &&
    Number.isSafeInteger(record.size) &&
    record.size >= 0
  );
}

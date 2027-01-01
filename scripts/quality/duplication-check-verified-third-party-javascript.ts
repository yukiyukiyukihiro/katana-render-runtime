import { createHash } from "node:crypto";
import { lstatSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { DrawioSourceKind } from "../drawio/resource-common";
import {
  type AssetEntry,
  type AssetManifest,
  assetManifestSchema,
  type Chunk,
  type ExceptionSide,
  type Policy,
  policySchema,
} from "./duplication-schema";
import { OWNED_SOURCE_FORMATS } from "./owned-source-inventory";
export function sha256(value: Uint8Array | string): string {
  return createHash("sha256").update(value).digest("hex");
}
export function fail(message: string): never {
  throw new Error(message);
}
export function readPolicy(file: string): Policy {
  return policySchema.parse(JSON.parse(readFileSync(file, "utf8")));
}
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function sameStrings(value: string[], expected: string[]): boolean {
  return value.length === expected.length && value.every((item, index) => item === expected[index]);
}
export function verifiedThirdPartyJavascript(
  repo: string,
  sourcePaths: string[],
  manifestPath: string,
  resourcesRoot: string,
  sourceKinds: string[],
): Map<string, string> {
  const expectedManifestPath = `${resourcesRoot}/drawio-resource-manifest.json`;
  if (manifestPath !== expectedManifestPath)
    fail("Draw.io asset manifest path is not the pinned repository manifest");
  const manifest = readAssetManifest(repo, manifestPath, resourcesRoot);
  const absoluteRoot = path.resolve(repo, resourcesRoot);
  const sourceSet = new Set(sourcePaths);
  const excluded = new Map<string, string>();
  for (const entry of manifest.resources) {
    if (
      !sourceKinds.includes(entry.sourceKind) ||
      OWNED_SOURCE_FORMATS[path.extname(entry.logicalPath)] !== "javascript"
    )
      continue;
    const identity = verifyManifestJavascript(absoluteRoot, sourceSet, entry);
    excluded.set(identity.path, identity.sha256);
  }
  return excluded;
}
function readAssetManifest(
  repo: string,
  manifestPath: string,
  resourcesRoot: string,
): AssetManifest {
  const manifest = assetManifestSchema.parse(
    JSON.parse(readFileSync(path.join(repo, manifestPath), "utf8")),
  );
  if (manifest.resourcesRoot !== resourcesRoot)
    fail("invalid Draw.io resource manifest root or schema");
  const { resources } = manifest;
  const logicalPaths = resources.map((entry) => entry.logicalPath);
  if (new Set(logicalPaths).size !== logicalPaths.length)
    fail("duplicate Draw.io resource logicalPath");
  for (const entry of resources) {
    if (DrawioSourceKind.fromLogicalPath(entry.logicalPath) !== entry.sourceKind) {
      fail(`Draw.io resource sourceKind does not match logicalPath: ${entry.logicalPath}`);
    }
  }
  return manifest;
}
function verifyManifestJavascript(
  absoluteRoot: string,
  sourceSet: Set<string>,
  entry: AssetEntry,
): { path: string; sha256: string } {
  const absolute = path.resolve(absoluteRoot, entry.logicalPath);
  const relative = path.relative(absoluteRoot, absolute);
  if (relative === ".." || relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative)) {
    fail("Draw.io resource logicalPath escapes resourcesRoot");
  }
  if (!sourceSet.has(absolute))
    fail(`manifested third-party JavaScript is missing from source roots: ${entry.logicalPath}`);
  if (lstatSync(absolute).isSymbolicLink() || !lstatSync(absolute).isFile()) {
    fail(`manifested third-party JavaScript is not a regular file: ${entry.logicalPath}`);
  }
  if (
    statSync(absolute).size !== entry.byteSize ||
    sha256(readFileSync(absolute)) !== entry.sha256
  ) {
    fail(`Draw.io asset manifest hash/size mismatch: ${entry.logicalPath}`);
  }
  return { path: absolute, sha256: entry.sha256 };
}
export function filterVerifiedAssets(
  sourcePaths: string[],
  excludedAssets: Map<string, string>,
): string[] {
  return sourcePaths.filter((file) => !excludedAssets.has(file));
}
export function sourceHashes(paths: string[]): Map<string, string> {
  return new Map(paths.map((file) => [file, sha256(readFileSync(file))]));
}
function safeReportPath(repo: string, file: string): string {
  if (!path.isAbsolute(file)) fail(`engine report path is not absolute: ${file}`);
  const resolved = path.resolve(file);
  const relative = path.relative(repo, resolved);
  if (relative === ".." || relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative)) {
    fail(`engine report path escapes repository: ${file}`);
  }
  return resolved;
}
export function cloneKey(side: ExceptionSide): string {
  return `${side.path}:${side.start.line}:${side.start.column}-${side.end.line}:${side.end.column}`;
}
export function pairKey(first: ExceptionSide, second: ExceptionSide): string {
  return [cloneKey(first), cloneKey(second)].sort().join(" | ");
}
export function sideFromChunk(
  repo: string,
  chunk: Chunk,
  hashes: Map<string, string>,
): ExceptionSide {
  const absolute = safeReportPath(repo, chunk.name);
  const relative = path.relative(repo, absolute).split(path.sep).join("/");
  const digest = hashes.get(absolute);
  if (digest === undefined)
    fail(`engine reported a file outside the scanned source set: ${chunk.name}`);
  return { path: relative, sha256: digest, start: chunk.startLoc, end: chunk.endLoc };
}

import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import {
  observeAssetAncestors,
  sameRoleCaptureContext,
} from "./raster-comparison-binding-physical-file-identity";
import { absolute, type DirectoryStamp } from "./raster-comparison-binding-role-config-input";
import type { RasterRole, rasterCaptureContext } from "./raster-production-binding";
export function validateOtherRoleContext(
  ctxVerifiedContexts: Map<string, ReturnType<typeof rasterCaptureContext>>,
  role: RasterRole,
  slug: string,
  context: ReturnType<typeof rasterCaptureContext>,
): void {
  const other = ctxVerifiedContexts.get(
    `${role === "official" ? "candidate" : "official"}/${slug}`,
  );
  if (other !== undefined && !sameRoleCaptureContext(other, context)) {
    throw new Error(`Actual role capture context mismatch: ${slug}`);
  }
}
export function resolveRuntimeAsset(
  ctxRepositoryRoot: string,
  ctxObserveRepositoryRoot: () => void,
  ctxRelativeAssetAncestors: Map<string, DirectoryStamp[]>,
  ctxReadObservedFile: (filePath: string) => Buffer,
  assetPath: string,
): string {
  if (path.isAbsolute(assetPath)) return absolute(assetPath);
  if (
    assetPath === "" ||
    path.normalize(assetPath) !== assetPath ||
    assetPath.split(path.sep).some((part) => part === ".." || part === ".")
  ) {
    throw new Error("Unsafe relative raster runtime asset path");
  }
  const resolved = path.resolve(ctxRepositoryRoot, assetPath);
  const relative = path.relative(ctxRepositoryRoot, resolved);
  if (
    relative === "" ||
    relative === ".." ||
    relative.startsWith(`..${path.sep}`) ||
    path.isAbsolute(relative) ||
    fs.realpathSync(resolved) !== resolved
  ) {
    throw new Error("Relative raster runtime asset escapes trusted canonical repository root");
  }
  ctxObserveRepositoryRoot();
  const ancestors = observeAssetAncestors(ctxRepositoryRoot, resolved);
  const previous = ctxRelativeAssetAncestors.get(resolved);
  if (previous !== undefined && !isDeepStrictEqual(previous, ancestors)) {
    throw new Error("Relative raster runtime asset ancestors changed");
  }
  ctxRelativeAssetAncestors.set(resolved, ancestors);
  ctxReadObservedFile(resolved);
  return resolved;
}
export function sameDirectoryStamp(left: DirectoryStamp, right: DirectoryStamp): boolean {
  return (
    left.path === right.path &&
    String(left.dev) === String(right.dev) &&
    String(left.ino) === String(right.ino) &&
    left.mode === right.mode &&
    left.size === right.size &&
    left.mtimeNs === right.mtimeNs &&
    left.ctimeNs === right.ctimeNs
  );
}

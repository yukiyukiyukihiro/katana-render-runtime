import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import {
  directoryStamp,
  pinnedBuilderInput,
  proofBuilderInput,
  readPhysicalFile,
} from "./raster-comparison-binding-physical-file";
import {
  absolute,
  type DirectoryStamp,
  object,
  RAW_VIEWPORT_POLICY,
  type RasterRoleConfigInput,
  type RoleBinding,
} from "./raster-comparison-binding-role-config-input";
import { validatedBuilderProcess } from "./raster-comparison-binding-validated-builder-process";
import {
  parseRasterProductionReceipt,
  type RasterFileIdentity,
  type RasterPairObservation,
  type RasterRole,
  type rasterCaptureContext,
  sameRasterFileIdentity,
} from "./raster-production-binding";
import { rawHtmlSvgViewBoxSize } from "./svg-viewbox-size";
// 解決時の制約を実際のfd読取と最終閉検査へ持ち越し、外部targetを新しいpinにしない。
export function observeAssetAncestors(ctxRepositoryRoot: string, filePath: string) {
  const relative = path.relative(ctxRepositoryRoot, filePath);
  if (
    relative === "" ||
    relative === ".." ||
    relative.startsWith(`..${path.sep}`) ||
    path.isAbsolute(relative)
  ) {
    throw new Error("Relative raster runtime asset escapes trusted canonical repository root");
  }
  const directories: string[] = [];
  for (const part of relative.split(path.sep).slice(0, -1)) {
    const parent = directories.at(-1) ?? ctxRepositoryRoot;
    directories.push(path.join(parent, part));
  }
  return directories.map((directory) => {
    const stamp = fs.lstatSync(directory, { bigint: true });
    if (
      !stamp.isDirectory() ||
      stamp.isSymbolicLink() ||
      fs.realpathSync(directory) !== directory
    ) {
      throw new Error("Relative raster runtime asset escapes trusted canonical repository root");
    }
    return { path: directory, ...directoryStamp(stamp) };
  });
}
export function assertRelativeAssetBoundary(
  ctxRelativeAssetAncestors: Map<string, DirectoryStamp[]>,
  ctxRepositoryRoot: string,
  filePath: string,
) {
  const expected = ctxRelativeAssetAncestors.get(filePath);
  if (expected === undefined) return;
  if (
    !isDeepStrictEqual(expected, observeAssetAncestors(ctxRepositoryRoot, filePath)) ||
    fs.realpathSync(filePath) !== filePath
  ) {
    throw new Error("Relative raster runtime asset boundary changed");
  }
}
export function requireRoleBinding(
  ctxRoles: Map<RasterRole, RoleBinding>,
  role: RasterRole,
): RoleBinding {
  const value = ctxRoles.get(role);
  if (value === undefined) throw new Error(`Missing trusted raster role ${role}`);
  return value;
}
export function validateRawViewport(
  pair: RasterPairObservation,
  context: ReturnType<typeof rasterCaptureContext>,
): void {
  if (context.captureResize !== RAW_VIEWPORT_POLICY) return;
  const size = rawHtmlSvgViewBoxSize(pair.sourceSvg.toString("utf8"));
  if (size === undefined) throw new Error(`Raw SVG viewBox missing: ${pair.slug}`);
  const expected = { width: Math.ceil(size.width) + 24, height: Math.ceil(size.height) + 24 };
  if (!isDeepStrictEqual(context.viewport, expected)) {
    throw new Error(`Raw SVG viewport differs from capture: ${pair.slug}`);
  }
}
export function sameRoleCaptureContext(
  left: ReturnType<typeof rasterCaptureContext>,
  right: ReturnType<typeof rasterCaptureContext>,
): boolean {
  if (left.captureResize !== RAW_VIEWPORT_POLICY || right.captureResize !== RAW_VIEWPORT_POLICY) {
    return isDeepStrictEqual(left, right);
  }
  return isDeepStrictEqual({ ...left, viewport: null }, { ...right, viewport: null });
}
export function assertPinnedInputsUnchanged(pins: Map<string, RasterFileIdentity>): void {
  for (const [file, pin] of pins) {
    if (!sameRasterFileIdentity(physicalFileIdentity(file), pin)) {
      throw new Error(`Raster builder input changed: ${file}`);
    }
  }
}
export function comparisonRoleConfig(
  role: RasterRole,
  input: RasterRoleConfigInput,
  inventory: string[],
  root: string,
  pins: Map<string, RasterFileIdentity>,
) {
  const receiptInput = pinnedBuilderInput(input.receiptPath, input.receiptSha256, pins);
  const receipt = parseRasterProductionReceipt(receiptInput.bytes);
  const proofInput = pinnedBuilderInput(
    input.processEvidencePath,
    input.processEvidenceSha256,
    pins,
  );
  const proof = object(JSON.parse(proofInput.bytes.toString("utf8")), "raster process proof");
  if (
    proof.schema !== "krr-mermaid-raster-process-evidence-v1" ||
    proof.diagnosticOnly !== true ||
    proof.accepted !== false ||
    proof.descendantClosureProved !== false ||
    proof.role !== role ||
    receipt.role !== role ||
    proof.attempt !== receipt.attempt ||
    proof.nonce !== receipt.nonce ||
    !isDeepStrictEqual(receipt.inventory, inventory)
  )
    throw new Error("Raster process proof does not bind the requested producer");
  const proofReceipt = proofBuilderInput(proof.receipt, pins);
  if (!sameRasterFileIdentity(proofReceipt.identity, receiptInput.identity))
    throw new Error("Raster process proof receipt differs");
  const process = validatedBuilderProcess(proof, role, root, pins);
  const manifests = inventory.map((slug) => ({
    slug,
    sha256: pinnedBuilderInput(
      path.join(absolute(input.pairDirectory), `${slug}.pair.json`),
      undefined,
      pins,
    ).identity.sha256,
  }));
  return {
    receiptPath: receiptInput.identity.path,
    receiptSha256: receiptInput.identity.sha256,
    attempt: receipt.attempt,
    nonce: receipt.nonce,
    inventory,
    observedEndpoints: receipt.endpoints,
    observedCaptures: receipt.rows.map(({ slug, loadedSvgSha256, capture }) => ({
      slug,
      loadedSvgSha256,
      capture,
    })),
    observedPairManifests: manifests,
    browserProcess: process,
  };
}
export function physicalFileIdentity(filePath: string): RasterFileIdentity {
  return readPhysicalFile(filePath).identity;
}

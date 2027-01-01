import fs from "node:fs";
import path from "node:path";
import { directoryStamp, readPhysicalFile } from "./raster-comparison-binding-physical-file";
import {
  assertPinnedInputsUnchanged,
  assertRelativeAssetBoundary,
  comparisonRoleConfig,
  physicalFileIdentity,
  requireRoleBinding,
  validateRawViewport,
} from "./raster-comparison-binding-physical-file-identity";
import {
  resolveRuntimeAsset,
  sameDirectoryStamp,
  validateOtherRoleContext,
} from "./raster-comparison-binding-resolve-runtime-asset";
import { readRole } from "./raster-comparison-binding-role";
import {
  absolute,
  type DirectoryStamp,
  digest,
  keys,
  object,
  type RasterRoleConfigInput,
  type RoleBinding,
} from "./raster-comparison-binding-role-config-input";
import type { JsonInput } from "./raster-json-input";
import {
  type RasterFileIdentity,
  type RasterPairObservation,
  type RasterRole,
  rasterCaptureContext,
  rasterSha256,
  sameRasterFileIdentity,
  verifyRasterProductionBinding,
} from "./raster-production-binding";
export class RasterComparisonBinding {
  private repositoryRoot = "";
  private repositoryStamp: DirectoryStamp | null = null;
  private readonly relativeAssetAncestors = new Map<string, DirectoryStamp[]>();
  private readonly pins = new Map<string, RasterFileIdentity>();
  private readonly verifiedContexts = new Map<string, ReturnType<typeof rasterCaptureContext>>();
  private readonly roles = new Map<RasterRole, RoleBinding>();

  static read(configPath: string, expectedSha256: string, inventory: string[]) {
    const binding = new RasterComparisonBinding();
    const bytes = binding.readObservedFile(absolute(configPath));
    if (rasterSha256(bytes) !== digest(expectedSha256)) {
      throw new Error("Externally pinned raster comparison config SHA mismatch");
    }
    const config = object(JSON.parse(bytes.toString("utf8")), "raster comparison config");
    keys(config, ["schema", "diagnosticOnly", "accepted", "trustedRepositoryRoot", "roles"]);
    if (
      config.schema !== "katana-mermaid-trusted-raster-comparison-v1" ||
      config.diagnosticOnly !== true ||
      config.accepted !== false
    ) {
      throw new Error("Unsupported trusted raster comparison config");
    }
    binding.initializeRepositoryRoot(absolute(config.trustedRepositoryRoot));
    const roles = object(config.roles, "raster roles");
    keys(roles, ["official", "candidate"]);
    for (const role of ["official", "candidate"] as const) {
      binding.roles.set(role, binding.readRole(role, roles[role], inventory));
    }
    binding.assertUnchanged();
    return binding;
  }

  static validateOfficialRole(
    repositoryRoot: string,
    input: RasterRoleConfigInput,
    inventory: string[],
  ): void {
    const binding = new RasterComparisonBinding();
    binding.initializeRepositoryRoot(repositoryRoot);
    const pins = new Map<string, RasterFileIdentity>();
    const role = comparisonRoleConfig("official", input, inventory, binding.repositoryRoot, pins);
    binding.roles.set(
      "official",
      binding.readRole("official", role as unknown as JsonInput, inventory),
    );
    for (const slug of inventory) {
      binding.readPairManifest(
        "official",
        slug,
        path.join(absolute(input.pairDirectory), `${slug}.pair.json`),
      );
    }
    binding.assertUnchanged();
    assertPinnedInputsUnchanged(pins);
  }

  private initializeRepositoryRoot(repositoryRoot: string): void {
    this.repositoryRoot = absolute(repositoryRoot);
    this.repositoryStamp = this.observeRepositoryRoot();
  }

  readObservedFile(filePath: string): Buffer {
    assertRelativeAssetBoundary(this.relativeAssetAncestors, this.repositoryRoot, filePath);
    const { identity, bytes } = readPhysicalFile(filePath);
    if (this.relativeAssetAncestors.has(filePath) && identity.canonical !== filePath) {
      throw new Error("Relative raster runtime asset canonical target changed while reading");
    }
    const previous = this.pins.get(filePath);
    if (previous !== undefined && !sameRasterFileIdentity(previous, identity)) {
      throw new Error(`Raster comparison input changed: ${filePath}`);
    }
    assertRelativeAssetBoundary(this.relativeAssetAncestors, this.repositoryRoot, filePath);
    this.pins.set(filePath, identity);
    return bytes;
  }

  readPairManifest(role: RasterRole, slug: string, filePath: string): Buffer {
    const expected = requireRoleBinding(this.roles, role).manifests.find(
      (row) => row.slug === slug,
    );
    const bytes = this.readObservedFile(filePath);
    if (expected === undefined || rasterSha256(bytes) !== expected.sha256) {
      throw new Error(`Externally pinned pair manifest differs: ${role}/${slug}`);
    }
    return bytes;
  }

  captureObservation(role: RasterRole, slug: string) {
    const observation = requireRoleBinding(this.roles, role).observations.find(
      (row) => row.slug === slug,
    );
    if (observation === undefined)
      throw new Error(`Missing trusted raster capture ${role}/${slug}`);
    return observation;
  }

  verifyRole(role: RasterRole, pairs: RasterPairObservation[]) {
    const value = requireRoleBinding(this.roles, role);
    verifyRasterProductionBinding(value.receiptBytes, value.trusted, pairs, value.endpoints);
    const contexts = pairs.map((pair) => rasterCaptureContext(pair.config, pair.capture));
    for (const [index, pair] of pairs.entries()) {
      const context = contexts[index];
      if (context === undefined) throw new Error("Missing verified capture context");
      validateRawViewport(pair, context);
      validateOtherRoleContext(this.verifiedContexts, role, pair.slug, context);
    }
    for (const [index, pair] of pairs.entries()) {
      const context = contexts[index];
      if (context === undefined) throw new Error("Missing verified capture context");
      this.verifiedContexts.set(`${role}/${pair.slug}`, context);
    }
  }

  requireRepositoryRoot(expectedCanonicalRoot: string) {
    this.observeRepositoryRoot();
    if (this.repositoryRoot !== absolute(expectedCanonicalRoot)) {
      throw new Error("Trusted raster repository anchor differs from comparison repository");
    }
  }
  resolveRuntimeAsset(assetPath: string): string {
    return resolveRuntimeAsset(
      this.repositoryRoot,
      this.observeRepositoryRoot.bind(this),
      this.relativeAssetAncestors,
      this.readObservedFile.bind(this),
      assetPath,
    );
  }

  private observeRepositoryRoot() {
    const stamp = fs.lstatSync(this.repositoryRoot, { bigint: true });
    if (
      !stamp.isDirectory() ||
      stamp.isSymbolicLink() ||
      fs.realpathSync(this.repositoryRoot) !== this.repositoryRoot
    ) {
      throw new Error("Trusted raster repository root must be a canonical directory");
    }
    const identity = { path: this.repositoryRoot, ...directoryStamp(stamp) };
    if (this.repositoryStamp !== null && !sameDirectoryStamp(identity, this.repositoryStamp)) {
      throw new Error("Trusted raster repository root changed");
    }
    return identity;
  }

  assertUnchanged() {
    for (const [filePath, identity] of this.pins) {
      assertRelativeAssetBoundary(this.relativeAssetAncestors, this.repositoryRoot, filePath);
      if (!sameRasterFileIdentity(identity, physicalFileIdentity(filePath))) {
        throw new Error(`Raster comparison endpoint drift: ${filePath}`);
      }
      assertRelativeAssetBoundary(this.relativeAssetAncestors, this.repositoryRoot, filePath);
    }
    this.observeRepositoryRoot();
  }
  private readRole(role: RasterRole, value: JsonInput, inventory: string[]): RoleBinding {
    return readRole(this.readObservedFile.bind(this), role, value, inventory);
  }
}

import fs from "node:fs";
import path from "node:path";
import { buildDrawioAristaResourceArchive } from "./arista-resource-archive";
import { buildDrawioResourceArchive } from "./drawio-resource-archive";
import {
  buildZenumlRuntimeAssetArchive,
  type CompressionMode,
  compressRuntimePackageAsset,
  syncDrawioLicenseFromVendor,
  ZENUML_RUNTIME_ASSET_ARCHIVE,
  ZENUML_RUNTIME_ASSET_INDEX,
  ZENUML_RUNTIME_ASSET_KINDS,
} from "./package-compression";
import {
  allDrawioResourceFiles,
  DRAWIO_ARISTA_ARCHIVE,
  DRAWIO_ARISTA_INDEX,
  DRAWIO_ARISTA_RESOURCE_PREFIX,
  DRAWIO_RESOURCE_ARCHIVE,
  DRAWIO_RESOURCE_GENERATED_DIR,
  DRAWIO_RESOURCE_INDEX,
  DRAWIO_RESOURCE_ROOT,
  generatedRustAssetInputPaths,
  generatedRustAssetPaths,
  isMainDrawioResource,
  removeStaleDrawioResourceIndexes,
} from "./package-resource-files";
import { publishedAristaArchive } from "./published-arista";
import {
  RuntimeAssetCatalog,
  type RuntimeAssetDefinition,
  RuntimeAssetPaths,
} from "./runtime-asset-common";

export type {
  DrawioResourceArchive,
  DrawioResourceArchiveFile,
  DrawioResourceArchiveGroupInfo,
  DrawioResourceArchiveIndexSource,
} from "./drawio-resource-archive";
export type {
  ZenumlRuntimeAssetArchive,
  ZenumlRuntimeAssetArchiveFile,
} from "./package-compression";
export {
  buildDrawioAristaResourceArchive,
  buildDrawioResourceArchive,
  buildZenumlRuntimeAssetArchive,
  compressRuntimePackageAsset,
  syncDrawioLicenseFromVendor,
};

type CompressionScope = "all" | "zenuml-only";
interface CompressionOptions {
  readonly mode: CompressionMode;
  readonly scope: CompressionScope;
}

const COMPRESSED_RUNTIME_ASSET_KINDS = new Set(["mermaid", "drawio"]);

export {
  generatedRustAssetInputPaths as generatedRuntimeRustAssetInputPaths,
  generatedRustAssetPaths as generatedRuntimeRustAssetPaths,
};

export class RuntimePackageAssetCompressor {
  generatedRustAssetPaths = generatedRustAssetPaths;
  generatedRustAssetInputPaths = generatedRustAssetInputPaths;

  static supports(definition: RuntimeAssetDefinition): boolean {
    return COMPRESSED_RUNTIME_ASSET_KINDS.has(definition.kind);
  }

  write(definition: RuntimeAssetDefinition, version = definition.version): void {
    this.assertSupported(definition);
    const compressed = this.compressedBytes(definition, version);
    const target = RuntimeAssetPaths.compressedAssetFile(definition, version);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, compressed);
  }

  check(definition: RuntimeAssetDefinition, version = definition.version): void {
    this.assertSupported(definition);
    const target = RuntimeAssetPaths.compressedAssetFile(definition, version);
    const expected = this.compressedBytes(definition, version);
    const actual = fs.existsSync(target) ? fs.readFileSync(target) : undefined;
    if (actual === undefined || !actual.equals(expected)) {
      throw new Error(`Compressed runtime package asset is stale: ${target}`);
    }
  }

  async run(mode: CompressionMode, scope: CompressionScope = "all"): Promise<void> {
    if (scope === "zenuml-only") {
      this.syncZenumlRuntimeAssets(mode);
      return;
    }
    for (const definition of RuntimeAssetCatalog.all().filter((it) =>
      RuntimePackageAssetCompressor.supports(it),
    )) {
      if (mode === "--write") {
        this.write(definition);
      } else {
        this.check(definition);
      }
    }
    syncDrawioLicenseFromVendor(process.cwd(), mode);
    await this.syncDrawioResources(mode);
    this.syncZenumlRuntimeAssets(mode);
  }

  private compressedBytes(definition: RuntimeAssetDefinition, version: string): Buffer {
    return compressRuntimePackageAsset(
      fs.readFileSync(RuntimeAssetPaths.assetFile(definition, version)),
    );
  }

  private assertSupported(definition: RuntimeAssetDefinition): void {
    if (!RuntimePackageAssetCompressor.supports(definition)) {
      throw new Error(`Runtime asset is not package-compressed: ${definition.kind}`);
    }
  }

  private async syncDrawioResources(mode: CompressionMode): Promise<void> {
    const allResourceFiles = allDrawioResourceFiles(DRAWIO_RESOURCE_ROOT);
    const resourceFiles = allResourceFiles.filter((file) => isMainDrawioResource(file.path));
    const archive = buildDrawioResourceArchive(resourceFiles);
    this.syncFile(mode, DRAWIO_RESOURCE_ARCHIVE, archive.compressedBytes);
    this.syncFile(mode, DRAWIO_RESOURCE_INDEX, Buffer.from(archive.indexSource, "utf8"));
    for (const source of archive.indexSources) {
      this.syncFile(
        mode,
        path.join(DRAWIO_RESOURCE_GENERATED_DIR, source.fileName),
        Buffer.from(source.source, "utf8"),
      );
    }
    const arista = await buildDrawioAristaResourceArchive(
      allResourceFiles.filter((file) => file.path.startsWith(DRAWIO_ARISTA_RESOURCE_PREFIX)),
      publishedAristaArchive(),
    );
    this.syncFile(mode, DRAWIO_ARISTA_ARCHIVE, arista.compressedBytes);
    this.syncFile(mode, DRAWIO_ARISTA_INDEX, Buffer.from(arista.indexSource, "utf8"));
    removeStaleDrawioResourceIndexes(mode, archive.indexSources);
  }

  private syncZenumlRuntimeAssets(mode: CompressionMode): void {
    const archive = buildZenumlRuntimeAssetArchive(
      ZENUML_RUNTIME_ASSET_KINDS.map((kind) => {
        const definition = RuntimeAssetCatalog.byKind(kind);
        return {
          kind,
          bytes: fs.readFileSync(RuntimeAssetPaths.assetFile(definition)),
        };
      }),
    );
    this.syncFile(mode, ZENUML_RUNTIME_ASSET_ARCHIVE, archive.compressedBytes);
    this.syncFile(mode, ZENUML_RUNTIME_ASSET_INDEX, Buffer.from(archive.indexSource, "utf8"));
  }

  private syncFile(mode: CompressionMode, target: string, expected: Buffer): void {
    if (mode === "--write") {
      fs.mkdirSync(path.dirname(target), { recursive: true });
      fs.writeFileSync(target, expected);
      return;
    }
    const actual = fs.existsSync(target) ? fs.readFileSync(target) : undefined;
    if (actual === undefined || !actual.equals(expected)) {
      throw new Error(`Compressed runtime package asset is stale: ${target}`);
    }
  }
}

export function parseCompressionOptions(argv: readonly string[]): CompressionOptions {
  const modes = argv.filter(
    (arg): arg is CompressionMode => arg === "--check" || arg === "--write",
  );
  const scopes = argv.filter((arg) => arg === "--zenuml-only");
  if (argv.length !== modes.length + scopes.length || modes.length !== 1 || scopes.length > 1) {
    throw new Error("Usage: runtime-package-asset-compressor.ts <--check|--write> [--zenuml-only]");
  }
  const mode = modes[0];
  if (mode === undefined) {
    throw new Error("Compression mode is missing");
  }
  return { mode, scope: scopes.length === 1 ? "zenuml-only" : "all" };
}

if (import.meta.main) {
  const options = parseCompressionOptions(process.argv.slice(2));
  await new RuntimePackageAssetCompressor().run(options.mode, options.scope);
}

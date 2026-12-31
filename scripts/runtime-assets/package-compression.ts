import fs from "node:fs";
import path from "node:path";
import { brotliCompressSync, constants } from "node:zlib";
import { RuntimeAssetCatalog, RuntimeAssetPaths } from "./runtime-asset-common";

export type CompressionMode = "--check" | "--write";
export const ZENUML_RUNTIME_ASSET_KINDS = ["zenuml-core", "mermaid-zenuml"] as const;
const DRAWIO_LICENSE_SOURCE = path.join(
  RuntimeAssetPaths.vendorDir(RuntimeAssetCatalog.byKind("drawio")),
  "LICENSE",
);
const DRAWIO_LICENSE_TARGET = path.join(
  "crates",
  "katana-render-runtime-assets",
  "assets",
  "licenses",
  "drawio",
  "LICENSE",
);
const ZENUML_RUNTIME_ASSET_GENERATED_DIR = path.join(
  "crates",
  "katana-render-runtime",
  "src",
  "markdown",
  "generated",
);
export const ZENUML_RUNTIME_ASSET_ARCHIVE = path.join(
  ZENUML_RUNTIME_ASSET_GENERATED_DIR,
  "zenuml-runtime-assets.bin.br",
);
export const ZENUML_RUNTIME_ASSET_INDEX = path.join(
  ZENUML_RUNTIME_ASSET_GENERATED_DIR,
  "zenuml-runtime-assets-index.rs",
);

export interface ZenumlRuntimeAssetArchiveFile {
  readonly kind: (typeof ZENUML_RUNTIME_ASSET_KINDS)[number];
  readonly bytes: Uint8Array;
}

export interface ZenumlRuntimeAssetArchive {
  readonly compressedBytes: Buffer;
  readonly indexSource: string;
}

export function syncDrawioLicenseFromVendor(repositoryRoot: string, mode: CompressionMode): void {
  const source = path.join(repositoryRoot, DRAWIO_LICENSE_SOURCE);
  const target = path.join(repositoryRoot, DRAWIO_LICENSE_TARGET);
  const expected = fs.readFileSync(source);
  if (mode === "--write") {
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, expected);
    return;
  }
  const actual = fs.existsSync(target) ? fs.readFileSync(target) : undefined;
  if (actual === undefined || !actual.equals(expected)) {
    throw new Error(`Draw.io package license is missing or differs from vendor source: ${target}`);
  }
}

export function compressRuntimePackageAsset(bytes: Uint8Array): Buffer {
  return brotliCompressSync(bytes, {
    params: {
      [constants.BROTLI_PARAM_MODE]: constants.BROTLI_MODE_TEXT,
      [constants.BROTLI_PARAM_QUALITY]: constants.BROTLI_MAX_QUALITY,
    },
  });
}

export function buildZenumlRuntimeAssetArchive(
  files: readonly ZenumlRuntimeAssetArchiveFile[],
): ZenumlRuntimeAssetArchive {
  const contents: Buffer[] = [];
  const constants: string[] = [];
  let offset = 0;
  for (const kind of ZENUML_RUNTIME_ASSET_KINDS) {
    const file = files.find((it) => it.kind === kind);
    if (file === undefined) {
      throw new Error(`ZenUML runtime asset is missing: ${kind}`);
    }
    const bytes = Buffer.from(file.bytes);
    const prefix = kind.toUpperCase().replaceAll("-", "_");
    contents.push(bytes);
    if (kind === "zenuml-core") {
      constants.push("#[cfg(test)]");
    }
    constants.push(`pub(super) const ${prefix}_ASSET_OFFSET: usize = ${offset};`);
    if (kind === "zenuml-core") {
      constants.push("#[cfg(test)]");
    }
    constants.push(`pub(super) const ${prefix}_ASSET_LENGTH: usize = ${bytes.length};`);
    offset += bytes.length;
  }
  const rawBytes = Buffer.concat(contents);
  return {
    compressedBytes: compressRuntimePackageAsset(rawBytes),
    indexSource: [
      ...constants,
      `pub(super) const ZENUML_RUNTIME_ASSETS_UNCOMPRESSED_LENGTH: usize = ${rawBytes.length};`,
      "",
    ].join("\n"),
  };
}

import fs from "node:fs";
import path from "node:path";
import { assertDrawioImageFormat } from "../drawio/resource-image-validation";
import {
  type DrawioResourceArchiveFile,
  type DrawioResourceArchiveIndexSource,
  drawioResourceArchiveGroup,
} from "./drawio-resource-archive";
import {
  type CompressionMode,
  ZENUML_RUNTIME_ASSET_INDEX,
  ZENUML_RUNTIME_ASSET_KINDS,
} from "./package-compression";
import { RuntimeAssetCatalog, RuntimeAssetPaths } from "./runtime-asset-common";
export const DRAWIO_RESOURCE_ROOT = path.join(
  "crates",
  "katana-render-runtime",
  "src",
  "markdown",
  "drawio_renderer",
  "js_runtime",
  "resources",
);
export const DRAWIO_ARISTA_RESOURCE_PREFIX = "drawio-libs/libs/arista/";

export function isMainDrawioResource(path: string): boolean {
  return !path.startsWith("drawio-libs/");
}
export const DRAWIO_RESOURCE_GENERATED_DIR = path.join(
  "crates",
  "katana-render-runtime",
  "src",
  "markdown",
  "drawio_renderer",
  "generated",
);
export const DRAWIO_RESOURCE_ARCHIVE = path.join(
  DRAWIO_RESOURCE_GENERATED_DIR,
  "drawio-resources.bin.br",
);
export const DRAWIO_RESOURCE_INDEX = path.join(
  DRAWIO_RESOURCE_GENERATED_DIR,
  "drawio-resources-index.rs",
);
export const DRAWIO_ARISTA_ARCHIVE = path.join(
  "crates",
  "katana-render-runtime-assets",
  "assets",
  "drawio-arista-resources.bin.br",
);
export const DRAWIO_ARISTA_INDEX = path.join(
  "crates",
  "katana-render-runtime-assets",
  "src",
  "drawio_arista_resources_index.rs",
);
export function generatedRustAssetInputPaths(repositoryRoot: string): string[] {
  const repository = path.resolve(repositoryRoot);
  assertCanonicalDirectory(repository, DRAWIO_RESOURCE_ROOT);
  const resourcesRoot = path.join(repository, DRAWIO_RESOURCE_ROOT);
  const drawioInputs = allDrawioResourceFileNames(resourcesRoot)
    .filter(
      (filePath) =>
        isMainDrawioResource(filePath) || filePath.startsWith(DRAWIO_ARISTA_RESOURCE_PREFIX),
    )
    .map((filePath) => path.posix.join(DRAWIO_RESOURCE_ROOT.split(path.sep).join("/"), filePath));
  const zenumlInputs = ZENUML_RUNTIME_ASSET_KINDS.map((kind) =>
    RuntimeAssetPaths.assetFile(RuntimeAssetCatalog.byKind(kind)).split(path.sep).join("/"),
  );
  return [...drawioInputs, ...zenumlInputs].sort();
}

export function generatedRustAssetPaths(repositoryRoot: string): string[] {
  const resourcesRoot = path.join(repositoryRoot, DRAWIO_RESOURCE_ROOT);
  const indexNames = new Set(
    allDrawioResourceFileNames(resourcesRoot)
      .filter(isMainDrawioResource)
      .map((filePath) => `drawio-resources-${drawioResourceArchiveGroup(filePath)}-index.rs`),
  );
  const repositoryPaths = (names: string[]): string[] =>
    names.map((name) => name.split(path.sep).join("/"));
  return repositoryPaths([
    path.join(DRAWIO_RESOURCE_GENERATED_DIR, "drawio-resources-index.rs"),
    ...[...indexNames].sort().map((name) => path.join(DRAWIO_RESOURCE_GENERATED_DIR, name)),
    DRAWIO_ARISTA_INDEX,
    ZENUML_RUNTIME_ASSET_INDEX,
  ]).sort();
}

export function allDrawioResourceFiles(root: string): DrawioResourceArchiveFile[] {
  return allDrawioResourceFileNames(root).map((filePath) => {
    const bytes = fs.readFileSync(path.join(root, filePath));
    assertDrawioImageFormat(filePath, bytes);
    return { path: filePath, bytes };
  });
}

function allDrawioResourceFileNames(root: string): string[] {
  return walkFiles(root)
    .filter((filePath) => path.relative(root, filePath) !== "drawio-resource-manifest.json")
    .map((filePath) => path.relative(root, filePath).split(path.sep).join("/"));
}

function assertCanonicalDirectory(repositoryRoot: string, relativePath: string): void {
  const canonicalRoot = fs.realpathSync(repositoryRoot);
  if (
    fs.lstatSync(repositoryRoot).isSymbolicLink() ||
    !fs.lstatSync(repositoryRoot).isDirectory() ||
    canonicalRoot !== repositoryRoot
  )
    throw new Error(`Repository root is not a canonical directory: ${repositoryRoot}`);
  let current = repositoryRoot;
  for (const part of relativePath.split(path.sep)) {
    current = path.join(current, part);
    const stat = fs.lstatSync(current);
    const physical = fs.realpathSync(current);
    if (
      stat.isSymbolicLink() ||
      !stat.isDirectory() ||
      (physical !== canonicalRoot && !physical.startsWith(`${canonicalRoot}${path.sep}`))
    )
      throw new Error(`Resource directory is not a canonical in-repository directory: ${current}`);
  }
}

function walkFiles(directory: string): string[] {
  return fs
    .readdirSync(directory, { withFileTypes: true })
    .sort((left, right) => left.name.localeCompare(right.name))
    .flatMap((entry) => {
      const entryPath = path.join(directory, entry.name);
      return entry.isDirectory() ? walkFiles(entryPath) : [entryPath];
    });
}

export function removeStaleDrawioResourceIndexes(
  mode: CompressionMode,
  sources: readonly DrawioResourceArchiveIndexSource[],
): void {
  const expected = new Set(sources.map(({ fileName }) => fileName));
  const stale = fs
    .readdirSync(DRAWIO_RESOURCE_GENERATED_DIR)
    .filter((fileName) => /^drawio-resources-.+-index\.rs$/.test(fileName))
    .filter((fileName) => !expected.has(fileName));
  if (stale.length === 0) {
    return;
  }
  if (mode === "--write") {
    for (const fileName of stale) {
      fs.unlinkSync(path.join(DRAWIO_RESOURCE_GENERATED_DIR, fileName));
    }
    return;
  }
  throw new Error(`Stale Draw.io resource indexes: ${stale.join(", ")}`);
}

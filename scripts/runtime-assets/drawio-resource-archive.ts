import { compressRuntimePackageAsset } from "./package-compression";
export interface DrawioResourceArchiveFile {
  readonly path: string;
  readonly bytes: Uint8Array;
}

export interface DrawioResourceArchive {
  readonly compressedBytes: Buffer;
  readonly indexSource: string;
  readonly indexSources: readonly DrawioResourceArchiveIndexSource[];
  readonly groups: readonly DrawioResourceArchiveGroupInfo[];
}

export interface DrawioResourceArchiveIndexSource {
  readonly fileName: string;
  readonly source: string;
}

export interface DrawioResourceArchiveGroupInfo {
  readonly name: string;
  readonly compressedStart: number;
  readonly compressedLength: number;
  readonly uncompressedLength: number;
}

interface DrawioResourceArchiveGroup {
  readonly name: string;
  readonly compressedBytes: Buffer;
  readonly uncompressedLength: number;
  readonly indexSource: DrawioResourceArchiveIndexSource & { readonly name: string };
}

export function buildDrawioResourceArchive(
  files: readonly DrawioResourceArchiveFile[],
): DrawioResourceArchive {
  const sorted = [...files].sort((left, right) => left.path.localeCompare(right.path));
  const groupedFiles = new Map<string, DrawioResourceArchiveFile[]>();
  const groupOrder = new Map<string, number>();
  let nextGroupOrder = 0;
  for (const file of sorted) {
    const group = drawioResourceArchiveGroup(file.path);
    const legacyGroup = drawioResourceArchiveLegacyGroup(file.path);
    const entries = groupedFiles.get(group) ?? [];
    entries.push(file);
    groupedFiles.set(group, entries);
    if (!groupOrder.has(group)) {
      const legacyOrder = groupOrder.get(legacyGroup);
      groupOrder.set(group, legacyOrder ?? nextGroupOrder);
      if (legacyOrder === undefined) {
        groupOrder.set(legacyGroup, nextGroupOrder);
        nextGroupOrder += 1;
      }
    }
  }
  const groups: DrawioResourceArchiveGroup[] = [...groupedFiles.entries()]
    .sort(([left], [right]) => (groupOrder.get(left) ?? 0) - (groupOrder.get(right) ?? 0))
    .map(([name, entries]) => {
      const contents: Buffer[] = [];
      const indexEntries: string[] = [];
      let offset = 0;
      for (const file of entries) {
        const bytes = Buffer.from(file.bytes);
        contents.push(bytes);
        indexEntries.push(`    (${JSON.stringify(file.path)}, ${offset}, ${bytes.length}),`);
        offset += bytes.length;
      }
      const indexName = drawioResourceArchiveIndexName(name);
      return {
        name,
        compressedBytes: compressRuntimePackageAsset(Buffer.concat(contents)),
        uncompressedLength: offset,
        indexSource: {
          fileName: `drawio-resources-${name}-index.rs`,
          source: indexArraySource(indexName, indexEntries),
          name: indexName,
        },
      };
    });
  const compressedBytes: Buffer[] = [];
  const groupEntries: string[] = [];
  const groupInfos: DrawioResourceArchiveGroupInfo[] = [];
  let compressedOffset = 0;
  for (const group of groups) {
    compressedBytes.push(group.compressedBytes);
    groupEntries.push(
      `    DrawioResourceArchiveGroup { compressed_start: ${compressedOffset}, compressed_length: ${group.compressedBytes.length}, uncompressed_length: ${group.uncompressedLength}, index: ${group.indexSource.name} },`,
    );
    groupInfos.push({
      name: group.name,
      compressedStart: compressedOffset,
      compressedLength: group.compressedBytes.length,
      uncompressedLength: group.uncompressedLength,
    });
    compressedOffset += group.compressedBytes.length;
  }
  const indexSource = [
    ...groups.map(({ indexSource }) => `include!("${indexSource.fileName}");`),
    "pub(super) const DRAWIO_RESOURCE_ARCHIVE_GROUPS: &[DrawioResourceArchiveGroup] = &[",
    ...groupEntries,
    "];",
    "",
  ].join("\n");
  return {
    compressedBytes: Buffer.concat(compressedBytes),
    indexSource,
    indexSources: groups.map(({ indexSource }) => ({
      fileName: indexSource.fileName,
      source: indexSource.source,
    })),
    groups: groupInfos,
  };
}

export function drawioResourceArchiveGroup(filePath: string): string {
  const directStencil = /^stencils\/([a-z0-9_-]+)\.xml$/.exec(filePath);
  if (directStencil !== null) {
    return `stencils-${directStencil[1]}`;
  }
  return drawioResourceArchiveLegacyGroup(filePath);
}

function drawioResourceArchiveLegacyGroup(filePath: string): string {
  if (filePath === "stencils/basic.xml") {
    return "stencils-basic";
  }
  const [root, child] = filePath.split("/");
  if (root === undefined || !/^[a-z0-9_-]+$/.test(root)) {
    throw new Error(`Unsupported Draw.io resource path: ${filePath}`);
  }
  if (child === undefined || !/^[a-z0-9_-]+$/.test(child)) {
    return root;
  }
  return `${root}-${child}`;
}

function drawioResourceArchiveIndexName(group: string): string {
  return `DRAWIO_RESOURCE_ARCHIVE_${group.toUpperCase().replaceAll("-", "_")}_INDEX`;
}

function indexArraySource(name: string, entries: readonly string[]): string {
  return [
    `pub(super) const ${name}: &[DrawioResourceArchiveEntry] = &[`,
    ...entries,
    "];",
    "",
  ].join("\n");
}

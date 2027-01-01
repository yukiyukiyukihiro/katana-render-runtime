import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { brotliDecompressSync } from "node:zlib";
import type { DrawioResourceArchiveFile } from "./drawio-resource-archive";

export interface AristaArchive {
  readonly compressedBytes: Buffer;
  readonly indexSource: string;
}

export function publishedAristaArchive(): AristaArchive {
  const directory: unknown = JSON.parse(
    execFileSync("python3", ["scripts/release/published_arista.py"], { encoding: "utf8" }),
  );
  if (typeof directory !== "string" || !path.isAbsolute(directory))
    throw new Error("Missing published Draw.io assets");
  return {
    compressedBytes: fs.readFileSync(path.join(directory, "assets/drawio-arista-resources.bin.br")),
    indexSource: fs.readFileSync(
      path.join(directory, "src/drawio_arista_resources_index.rs"),
      "utf8",
    ),
  };
}

export function publishedSvgs(archive: AristaArchive): ReadonlyMap<string, Buffer> {
  const raw = brotliDecompressSync(archive.compressedBytes);
  const entries = new Map<string, Buffer>();
  let offset = 0;
  for (const match of archive.indexSource.matchAll(/^ {4}\("([^"]+)", (\d+), (\d+)\),$/gm)) {
    const name = match[1];
    const size = Number(match[3]);
    if (
      !name ||
      entries.has(name) ||
      Number(match[2]) !== offset ||
      size < 1 ||
      offset + size > raw.length
    )
      throw new Error("Invalid Arista index entry");
    entries.set(name, raw.subarray(offset, offset + size));
    offset += size;
  }
  if (entries.size === 0 || offset !== raw.length) throw new Error("Incomplete Arista index");
  return entries;
}

// エンコーダーの版で圧縮結果が変わるため、公開版の WebP を元の SVG に戻して照合する。
export function publishedWebp(
  file: DrawioResourceArchiveFile,
  entries: ReadonlyMap<string, Buffer>,
): Buffer {
  const svg = entries.get(file.path);
  if (!svg) throw new Error(`Missing published Arista resource: ${file.path}`);
  const payload = /data:image\/webp;base64,([A-Za-z0-9+/]+=*)/.exec(svg.toString("utf8"))?.[1];
  if (!payload) throw new Error(`Missing published Arista WebP: ${file.path}`);
  return Buffer.from(payload, "base64");
}

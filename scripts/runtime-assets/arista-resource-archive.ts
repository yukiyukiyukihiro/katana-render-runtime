import decodePng from "@jsquash/png/decode";
import decodeWebp from "@jsquash/webp/decode";
import encodeWebp from "@jsquash/webp/encode";
import type { DrawioResourceArchiveFile } from "./drawio-resource-archive";
import { compressRuntimePackageAsset } from "./package-compression";
import { type AristaArchive, publishedSvgs, publishedWebp } from "./published-arista";

export async function buildDrawioAristaResourceArchive(
  files: readonly DrawioResourceArchiveFile[],
  owner?: AristaArchive,
): Promise<AristaArchive> {
  if (files.length === 0) throw new Error("Draw.io Arista resource archive is empty");
  const entriesByPath = owner && publishedSvgs(owner);
  const transformed: DrawioResourceArchiveFile[] = [];
  for (const file of files) {
    const payload = entriesByPath && publishedWebp(file, entriesByPath);
    const bytes = await transformAristaSvg(file.bytes, payload);
    if (entriesByPath && !entriesByPath.get(file.path)?.equals(bytes))
      throw new Error(`Published Arista SVG differs from source: ${file.path}`);
    transformed.push({ path: file.path, bytes });
  }
  const sorted = [...transformed].sort((left, right) => left.path.localeCompare(right.path));
  const rawBytes: Buffer[] = [];
  const entries: string[] = [];
  let offset = 0;
  for (const file of sorted) {
    rawBytes.push(Buffer.from(file.bytes));
    entries.push(`    (${JSON.stringify(file.path)}, ${offset}, ${file.bytes.length}),`);
    offset += file.bytes.length;
  }
  const archive = {
    compressedBytes: compressRuntimePackageAsset(Buffer.concat(rawBytes)),
    indexSource: [
      "pub static DRAWIO_ARISTA_RESOURCES_INDEX: &[(&str, usize, usize)] = &[",
      ...entries,
      "];",
      `pub const DRAWIO_ARISTA_RESOURCES_UNCOMPRESSED_LENGTH: usize = ${offset};`,
      "",
    ].join("\n"),
  };
  if (
    owner &&
    (archive.indexSource !== owner.indexSource ||
      !archive.compressedBytes.equals(owner.compressedBytes))
  )
    throw new Error("Generated Arista archive differs from published Draw.io assets");
  return archive;
}

async function transformAristaSvg(source: Uint8Array, payload?: Buffer): Promise<Buffer> {
  const svg = Buffer.from(source).toString("utf8");
  const marker = "data:image/png;base64,";
  const start = svg.indexOf(marker);
  if (start < 0) throw new Error("Arista SVG is missing its embedded PNG payload");
  const payloadStart = start + marker.length;
  const quote = ['"', "'"]
    .map((value) => svg.indexOf(value, payloadStart))
    .filter((value) => value >= 0)
    .sort((left, right) => left - right)[0];
  if (quote === undefined) throw new Error("Arista SVG has an unterminated PNG payload");
  const png = Buffer.from(svg.slice(payloadStart, quote).replace(/\s/g, ""), "base64");
  const image = await decodePng(png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength));
  const encoded = await encodeWebp(image, { lossless: 1, exact: 1, method: 4 });
  const webp = payload ?? Buffer.from(encoded);
  const candidates = payload ? [encoded, new Uint8Array(payload).buffer] : [encoded];
  for (const bytes of candidates) {
    const decoded = await decodeWebp(bytes);
    if (
      decoded.width !== image.width ||
      decoded.height !== image.height ||
      !Buffer.from(decoded.data).equals(Buffer.from(image.data))
    ) {
      throw new Error("Arista WebP lossless verification failed");
    }
  }
  return Buffer.from(
    `${svg.slice(0, start)}data:image/webp;base64,${webp.toString("base64")}${svg.slice(quote)}`,
    "utf8",
  );
}

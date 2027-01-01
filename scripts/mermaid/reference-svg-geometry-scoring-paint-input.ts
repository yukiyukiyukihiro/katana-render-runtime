import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import type { PaintProjectedReferenceInput } from "./neutral-svg-browser-rasterizer";
import type { ReferencePair } from "./reference_pair_repository";
export function prepareInputs(pairs: ReferencePair[], outputDirectory: string) {
  if (pairs.length === 0) throw new Error("Paint projection target inventory is empty");
  const inputs: PaintProjectedReferenceInput[] = [],
    sources = new Map<string, { official: string; candidate: string }>();
  for (const pair of pairs) {
    const official = readPinnedSvg(pair.officialSvgPath),
      candidate = readPinnedSvg(pair.katanaSvgPath);
    sources.set(pair.slug, { official: official.svg, candidate: candidate.svg });
    inputs.push(paintInput(pair, official, candidate, outputDirectory));
  }
  return { inputs, sources };
}
function readPinnedSvg(filePath: string) {
  if (fs.lstatSync(filePath).isSymbolicLink())
    throw new Error(`SVG source is a symlink: ${filePath}`);
  const bytes = fs.readFileSync(filePath);
  return { svg: bytes.toString("utf8"), sha256: digest(bytes) };
}
function paintInput(
  pair: ReferencePair,
  official: ReturnType<typeof readPinnedSvg>,
  candidate: ReturnType<typeof readPinnedSvg>,
  outputDirectory: string,
): PaintProjectedReferenceInput {
  const officialPngSha256 = fileSha256(pair.officialPath),
    candidatePngSha256 = fileSha256(pair.katanaPath);
  return {
    slug: pair.slug,
    officialSvgPath: pair.officialSvgPath,
    officialSvg: official.svg,
    officialSvgSha256: official.sha256,
    officialPngPath: pair.officialPath,
    officialPngSha256,
    candidateSvgPath: pair.katanaSvgPath,
    candidateSvg: candidate.svg,
    candidateSvgSha256: candidate.sha256,
    candidatePngPath: pair.katanaPath,
    candidatePngSha256,
    outputSvgPath: path.join(outputDirectory, `${pair.slug}-reference.svg`),
    outputPngPath: path.join(outputDirectory, `${pair.slug}-reference.png`),
  };
}
export function digest(bytes: Buffer): string {
  return createHash("sha256").update(bytes).digest("hex");
}

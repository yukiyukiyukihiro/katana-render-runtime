import fs from "node:fs";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import type { PaintProjectedReferenceInput } from "./neutral-svg-browser-rasterizer";
import {
  hashText,
  type PaintProjectionFixture,
  paintProjectionPaths,
  projectionOutput,
} from "./reference-svg-geometry-browser-native-shape-bridge-fixture";
export function createPaintProjectionInput(
  root: string,
  officialSvg: string,
  candidateSvg: string,
): PaintProjectedReferenceInput {
  const paths = paintProjectionPaths(root),
    png = Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
      "base64",
    );
  for (const outputPath of [
    paths.officialPngPath,
    paths.candidatePngPath,
    paths.missingLabelPngPath,
    paths.missingEdgePngPath,
  ])
    fs.writeFileSync(outputPath, png, { flag: "wx" });
  fs.writeFileSync(paths.officialSvgPath, officialSvg, { flag: "wx" });
  fs.writeFileSync(paths.candidateSvgPath, candidateSvg, { flag: "wx" });
  return projectionFixture(paths, officialSvg, candidateSvg, {
    officialPngSha256: fileSha256(paths.officialPngPath),
    candidatePngSha256: fileSha256(paths.candidatePngPath),
  }).input;
}
export function projectionFixture(
  paths: ReturnType<typeof paintProjectionPaths>,
  officialSvg: string,
  candidateSvg: string,
  screenshots: { officialPngSha256: string; candidatePngSha256: string },
): PaintProjectionFixture {
  const officialSvgSha256 = hashText(officialSvg),
    candidateSvgSha256 = hashText(candidateSvg),
    input: PaintProjectedReferenceInput = {
      slug: paths.slug,
      officialSvgPath: paths.officialSvgPath,
      officialSvg,
      officialSvgSha256,
      officialPngPath: paths.officialPngPath,
      officialPngSha256: screenshots.officialPngSha256,
      candidateSvgPath: paths.candidateSvgPath,
      candidateSvg,
      candidateSvgSha256,
      candidatePngPath: paths.candidatePngPath,
      candidatePngSha256: screenshots.candidatePngSha256,
      outputSvgPath: path.join(
        path.dirname(paths.officialSvgPath),
        "projected",
        `${paths.slug}-reference.svg`,
      ),
      outputPngPath: path.join(
        path.dirname(paths.officialSvgPath),
        "projected",
        `${paths.slug}-reference.png`,
      ),
    };
  return {
    input,
    neutralOfficial: neutralFixture(input, "official", paths.officialSvgPath, officialSvg),
    neutralCandidate: neutralFixture(input, "candidate", paths.candidateSvgPath, candidateSvg),
    missingLabelPngPath: paths.missingLabelPngPath,
    missingEdgePngPath: paths.missingEdgePngPath,
  };
}
function neutralFixture(
  input: PaintProjectedReferenceInput,
  role: "official" | "candidate",
  svgPath: string,
  svg: string,
) {
  const sourcePngPath = role === "official" ? input.officialPngPath : input.candidatePngPath,
    sourcePngSha256 = role === "official" ? input.officialPngSha256 : input.candidatePngSha256;
  return {
    slug: input.slug,
    role,
    svgPath,
    svg,
    svgSha256: role === "official" ? input.officialSvgSha256 : input.candidateSvgSha256,
    sourcePngPath,
    sourcePngSha256,
    outputSvgPath: path.join(
      path.dirname(input.officialSvgPath),
      "neutral",
      `${role}-${input.slug}.svg`,
    ),
    outputPngPath: path.join(
      path.dirname(input.officialSvgPath),
      "neutral",
      `${role}-${input.slug}.png`,
    ),
  };
}
export function invalidProjectionInput(root: string, output: string, slug: string) {
  const source = path.join(root, `${slug}-source`);
  fs.mkdirSync(source, { mode: 0o700 });
  const input = createPaintProjectionInput(
    source,
    paintProjectionSvgWithIds(["official-root", "target-a", "target-b"], "#444444"),
    paintProjectionSvgWithIds(["candidate-root", "shared", "shared"], "#4682d8"),
  );
  return projectionOutput(input, output, slug);
}
export function paintProjectionSvgWithIds(
  ids: readonly [string, string, string],
  fill: string,
): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" id="${ids[0]}" width="160" height="80" viewBox="0 0 160 80"><g id="${ids[1]}" fill="${fill}"><rect id="${ids[2]}" x="4" y="4" width="152" height="72" fill="${fill}"/><text x="10" y="45" fill="#222" font-family="Arial, sans-serif" font-size="18">ID MAP</text></g></svg>`;
}
export function paintProjectionSvg(fill: string, text: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="160" height="80" viewBox="0 0 160 80"><rect x="4" y="4" width="152" height="72" rx="4" fill="${fill}" stroke="${fill}"/><line x1="20" y1="20" x2="140" y2="60" stroke="${text}" stroke-width="3"/><text x="10" y="45" fill="${text}" font-family="Arial, sans-serif" font-size="18">DELETE LABEL TEXT</text></svg>`;
}

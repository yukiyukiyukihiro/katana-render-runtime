import fs from "node:fs";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  NATIVE_FRAME_EVIDENCE_SCHEMA,
  NATIVE_FRAME_TARGETS,
  type NativeFrameCaptureOptions,
  type NativeFrameEvidence,
  nativeFrameCaptureWrapper,
  nativeFrameEvidenceSchema,
  pngDimensions,
  pngName,
} from "./native-frame-evidence-capture-wrapper";
import {
  isPaintProjectedReferenceTargetSlug,
  PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA,
} from "./reference_svg_geometry";
export function buildNativeFrameEvidence(
  options: NativeFrameCaptureOptions,
  targets: readonly string[],
): NativeFrameEvidence {
  return {
    schema: NATIVE_FRAME_EVIDENCE_SCHEMA,
    language: options.language,
    probeBinary: options.probeBinary,
    runtime: options.runtime,
    sourceManifest: options.sourceManifest,
    config: options.config,
    fontContext: options.fontContext,
    rows: targets.map((slug) => captureRow(options, slug)),
  };
}
function captureRow(
  options: NativeFrameCaptureOptions,
  slug: string,
): NativeFrameEvidence["rows"][number] {
  const svgPath = path.join(options.sourceSvgDirectory, `${slug}.svg`),
    sourcePngPath = path.join(options.sourcePngDirectory, `${slug}.png`),
    svg = fs.readFileSync(svgPath, "utf8"),
    frame = pngDimensions(sourcePngPath),
    rowDirectory = path.join(options.outputDirectory, slug),
    outputDirectory = path.join(rowDirectory, "frames"),
    wrapperPath = path.join(rowDirectory, "input.html");
  fs.mkdirSync(rowDirectory, { recursive: true, mode: 0o700 });
  fs.mkdirSync(outputDirectory, { recursive: true, mode: 0o700 });
  fs.writeFileSync(wrapperPath, nativeFrameCaptureWrapper(svg, frame), {
    flag: "wx",
    mode: 0o600,
  });
  const argv = [
    options.probeBinary.path,
    "--input",
    wrapperPath,
    "--output",
    outputDirectory,
    "--width",
    String(frame.width),
    "--height",
    String(frame.height),
    "--scale",
    String(options.scale),
    "--scroll-y",
    String(options.scrollY),
  ];
  const result = Bun.spawnSync(argv, {
    cwd: options.root,
    env: process.env,
  });
  const stdoutPath = path.join(rowDirectory, "probe.stdout.raw"),
    stderrPath = path.join(rowDirectory, "probe.stderr.raw"),
    exitPath = path.join(rowDirectory, "probe.exit.json");
  fs.writeFileSync(stdoutPath, result.stdout ?? "", { flag: "wx", mode: 0o600 });
  fs.writeFileSync(stderrPath, result.stderr ?? "", { flag: "wx", mode: 0o600 });
  fs.writeFileSync(
    exitPath,
    `${JSON.stringify({ exitCode: result.exitCode, signal: result.signalCode ?? null, error: null })}\n`,
    { flag: "wx", mode: 0o600 },
  );
  if (result.exitCode !== 0 || result.signalCode !== undefined) {
    throw new Error(`Native frame probe failed: ${slug}`);
  }
  const pngPath = path.join(outputDirectory, pngName(frame));
  return {
    slug,
    inputSvg: pin(svgPath),
    sourcePng: pin(sourcePngPath),
    wrapperHtml: pin(wrapperPath),
    png: pin(pngPath),
    stdout: pin(stdoutPath),
    stderr: pin(stderrPath),
    exitEvidence: pin(exitPath),
    outputDirectory,
    frame,
    argv,
    exitCode: 0,
  };
}
function pin(filePath: string): { path: string; sha256: string } {
  return { path: path.resolve(filePath), sha256: fileSha256(filePath) };
}
export function parseNativeFrameEvidence(value: unknown): NativeFrameEvidence {
  return nativeFrameEvidenceSchema.parse(value);
}
export function verifyRequestedFrameInventory(
  evidence: NativeFrameEvidence,
  language: "en" | "ja",
  requestedSlugs?: readonly string[],
): void {
  const languageTargets =
      language === "ja" ? PAINT_PROJECTED_REFERENCE_TARGET_SLUGS_JA : NATIVE_FRAME_TARGETS,
    targets = requestedSlugs ?? languageTargets,
    geometryTargets = targets.filter(isPaintProjectedReferenceTargetSlug),
    actual = evidence.rows.map((row) => row.slug);
  if (
    geometryTargets.length !== languageTargets.length ||
    languageTargets.some((slug) => !geometryTargets.includes(slug)) ||
    new Set(targets).size !== targets.length
  ) {
    throw new Error("Native frame inventory must contain the exact C4/Tree target set");
  }
  if (
    actual.length !== targets.length ||
    new Set(actual).size !== actual.length ||
    JSON.stringify(actual) !== JSON.stringify(targets)
  ) {
    throw new Error("Native frame inventory differs from the exact requested fixture set");
  }
}
export function verifyPin(pin: { path: string; sha256: string }, label: string): void {
  const resolved = path.resolve(pin.path);
  if (resolved !== pin.path || !fs.existsSync(resolved) || fileSha256(resolved) !== pin.sha256) {
    throw new Error(`${label} changed or is not an absolute regular file`);
  }
  if (!fs.lstatSync(resolved).isFile() || fs.lstatSync(resolved).isSymbolicLink()) {
    throw new Error(`${label} must be a regular file`);
  }
}

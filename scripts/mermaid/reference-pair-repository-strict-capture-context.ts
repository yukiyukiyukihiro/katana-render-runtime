import { createHash } from "node:crypto";
import fs from "node:fs";
import { isDeepStrictEqual } from "node:util";
import { FixtureRepository } from "./diagram_update_fixtures";
import {
  type JsonValue,
  requireReferenceMode,
  requireStrictRenderedPair,
  sha256,
  verifyMermaidPair,
} from "./mermaid-pair-manifest";
import type { VerifiedNativeRenderBinding } from "./native-render-provenance";
import type { CliParsedOptions } from "./reference_compare_options";
import type { ReferencePair } from "./reference-pair-repository-mermaid-fixture-inventory";
import {
  configValue,
  recordValue,
  validateNativePairBinding,
  validateOfficialSourceProvenance,
} from "./reference-pair-repository-strict-official-source-provenance";

function validateCanonicalSourceBinding(
  ctxOptions: CliParsedOptions,
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  slug: string,
  official: ReturnType<typeof verifyMermaidPair>,
  candidate: ReturnType<typeof verifyMermaidPair>,
) {
  if (ctxOptions.fixturesDir === undefined) {
    throw new Error(`Strict source binding has no fixture directory: ${slug}`);
  }
  const fixture = new FixtureRepository(ctxOptions.fixturesDir).read(`${slug}.md`);
  const fenceSource = fixture.originalFenceSource;
  const canonicalSource = fixture.canonicalSource;
  if (fenceSource === undefined || canonicalSource === undefined) {
    throw new Error(`Strict source binding is incomplete for ${slug}`);
  }
  const expected = {
    originalFenceSourceSha256: sha256(Buffer.from(fenceSource, "utf8")),
    canonicalSourceSha256: sha256(Buffer.from(canonicalSource, "utf8")),
    originalFenceLanguage: fixture.fenceLanguage,
    sourceAdapterPolicy:
      fixture.fenceLanguage === "zenuml" ? "zenuml-prefix-v1" : "mermaid-fence-lines-v1",
    sourceMarkdownSha256: sha256(Buffer.from(fixture.markdown, "utf8")),
    referenceScope: ctxOptions.referenceScope ?? "formal",
  };
  for (const [key, value] of Object.entries(expected)) {
    if (
      configValue(official.config, key) !== value ||
      configValue(candidate.config, key) !== value
    ) {
      throw new Error(`Strict source binding mismatch for ${slug}: ${key}`);
    }
  }
  validateNativePairBinding(ctxNativeBindings, slug, candidate);
  validateOfficialSourceProvenance(slug, fenceSource, canonicalSource, expected, official);
}
export function validatePair(
  ctxOptions: CliParsedOptions,
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  pair: ReferencePair,
) {
  for (const filePath of [pair.officialPath, pair.katanaPath]) {
    if (!fs.existsSync(filePath))
      throw new Error(`Mermaid fixture inventory missing image: ${filePath}`);
  }
  const official = verifyMermaidPair(ctxOptions.officialDir, pair.slug, "official");
  const candidate = verifyMermaidPair(ctxOptions.katanaDir, pair.slug, "candidate");
  if (ctxOptions.referenceMode !== undefined && ctxOptions.referenceScope !== undefined) {
    requireReferenceMode(official, ctxOptions.referenceMode, ctxOptions.referenceScope);
    requireReferenceMode(candidate, ctxOptions.referenceMode, ctxOptions.referenceScope);
  }
  if (ctxOptions.referenceMode === "strictVendorOriginal") {
    requireStrictRenderedPair(official);
    requireStrictRenderedPair(candidate);
    validateCanonicalSourceBinding(ctxOptions, ctxNativeBindings, pair.slug, official, candidate);
    validateStrictCaptureContext(
      pair.slug,
      official.config,
      candidate.config,
      ctxOptions.referenceScope,
    );
  }
  const candidateSvgPath = pair.katanaSvgPath;
  if (!fs.existsSync(candidateSvgPath) || fs.lstatSync(candidateSvgPath).isSymbolicLink()) {
    throw new Error(
      `Mermaid fixture inventory missing or unsafe candidate SVG: ${candidateSvgPath}`,
    );
  }
  const candidateSvgSha = createHash("sha256")
    .update(fs.readFileSync(candidateSvgPath))
    .digest("hex");
  if (candidateSvgSha !== candidate.sourceSvgSha256) {
    throw new Error(`Mermaid candidate SVG differs from rasterized source for ${pair.slug}`);
  }
  return { official, candidate };
}
export function validateStrictCaptureContext(
  slug: string,
  official: JsonValue,
  candidate: JsonValue,
  scope: "formal" | "diagnostic" | undefined,
) {
  const current = "raw-svg-viewbox-viewport-before-assignment-v1";
  const officialPolicy = configValue(official, "captureResize"),
    candidatePolicy = configValue(candidate, "captureResize");
  if (scope === "formal" && (officialPolicy !== current || candidatePolicy !== current)) {
    throw new Error(`Strict formal capture requires raw viewport policy for ${slug}`);
  }
  for (const key of [
    "theme",
    "captureResize",
    "sourceFontUrls",
    "externalImageWaitPolicy",
  ] as const) {
    if (!isDeepStrictEqual(configValue(official, key), configValue(candidate, key))) {
      throw new Error(`Strict capture context mismatch for ${slug}: ${key}`);
    }
  }
  const officialViewport = configValue(official, "viewport"),
    candidateViewport = configValue(candidate, "viewport");
  if (officialPolicy !== current) {
    if (!isDeepStrictEqual(officialViewport, candidateViewport)) {
      throw new Error(`Strict capture context mismatch for ${slug}: viewport`);
    }
    return;
  }
  const officialScale = strictViewportScale(officialViewport),
    candidateScale = strictViewportScale(candidateViewport);
  if (officialScale !== candidateScale) {
    throw new Error(`Strict capture context mismatch for ${slug}: deviceScaleFactor`);
  }
}
function strictViewportScale(value: JsonValue | undefined): number {
  const viewport = recordValue(value ?? null, "capture viewport");
  if (
    typeof viewport.width !== "number" ||
    !Number.isSafeInteger(viewport.width) ||
    viewport.width <= 0 ||
    typeof viewport.height !== "number" ||
    !Number.isSafeInteger(viewport.height) ||
    viewport.height <= 0 ||
    typeof viewport.deviceScaleFactor !== "number" ||
    !Number.isFinite(viewport.deviceScaleFactor) ||
    viewport.deviceScaleFactor <= 0
  ) {
    throw new Error("Invalid strict capture viewport");
  }
  return viewport.deviceScaleFactor;
}
export function matchesGlob(fileName: string, glob: string): boolean {
  const escaped = glob
    .replace(/[.+^${}()|[\]\\]/g, "\\$&")
    .replace(/\*/g, ".*")
    .replace(/\?/g, ".");
  return new RegExp(`^${escaped}$`).test(fileName);
}

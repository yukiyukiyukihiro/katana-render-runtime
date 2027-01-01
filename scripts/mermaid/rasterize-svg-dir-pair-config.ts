import fs from "node:fs";
import path from "node:path";
import type { DiagramTheme } from "./diagram_theme";
import type { Fixture } from "./diagram_update_fixtures";
import { fileSha256, parseJsonValue, sha256 } from "./mermaid-pair-manifest";
import type { VerifiedNativeRenderBinding } from "./native-render-provenance";
import { SvgSourceFonts } from "./rasterize_svg_fonts";
import type { CliParsedOptions } from "./rasterize-svg-dir-cli-parsed-options";

function nativeBinding(
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  fixture: Fixture | undefined,
): VerifiedNativeRenderBinding {
  if (fixture === undefined) throw new Error("Strict native render binding requires a fixture");
  const binding = ctxNativeBindings.get(fixture.slug);
  if (binding === undefined)
    throw new Error(`Strict native render binding is missing ${fixture.slug}`);
  return binding;
}
function resolveNativeBindingConfig(
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  fixture: Fixture | undefined,
) {
  const binding = nativeBinding(ctxNativeBindings, fixture);
  return {
    nativeRenderBindingsSha256: binding.receiptSha256,
    nativeRenderBinarySha256: binding.receipt.binarySha256After,
    nativeSourceParserSha256: binding.receipt.sourceParserSha256After,
    nativeInputMarkdownSha256: binding.row.inputMarkdownSha256,
    nativeOutputSvgSha256: binding.row.outputSvgSha256,
  };
}
export function pairConfig(
  ctxOptions: CliParsedOptions,
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  ctxTheme: DiagramTheme,
  fixture: Fixture | undefined,
  svg: string,
  preparedViewport: { width: number; height: number } | null,
) {
  const playwrightPackage = parseJsonValue(
    fs.readFileSync(path.resolve("node_modules/playwright/package.json"), "utf8"),
    "Playwright package metadata",
  );
  if (
    typeof playwrightPackage !== "object" ||
    playwrightPackage === null ||
    Array.isArray(playwrightPackage)
  ) {
    throw new Error("Playwright package metadata is not an object");
  }
  const playwrightVersion = playwrightPackage.version;
  if (typeof playwrightVersion !== "string") {
    throw new Error("Playwright package metadata has no version");
  }
  const strict = ctxOptions.referenceMode === "strictVendorOriginal";
  const nativeBindingConfig = strict ? resolveNativeBindingConfig(ctxNativeBindings, fixture) : {};
  return {
    theme: ctxTheme.name,
    viewport: { ...(preparedViewport ?? { width: 1520, height: 845 }), deviceScaleFactor: 1 },
    initialViewport: { width: 1520, height: 845, deviceScaleFactor: 1 },
    captureResize: strict
      ? "raw-svg-viewbox-viewport-before-assignment-v1"
      : "svg-viewbox-or-dimensions-ceil-plus-24px-padding-v1",
    sourceFontUrls: strict ? [] : SvgSourceFonts.urls(svg),
    externalImageWaitPolicy: strict
      ? "svg-image-load-decode-positive-dimensions-and-frame-v2"
      : null,
    nodeVersion: process.version,
    bunVersion: process.versions.bun ?? null,
    playwrightVersion,
    referenceMode: ctxOptions.referenceMode,
    referenceScope: ctxOptions.referenceScope,
    originalFenceLanguage: fixture?.fenceLanguage ?? null,
    originalFenceSourceSha256:
      fixture?.originalFenceSource === undefined
        ? null
        : sha256(Buffer.from(fixture.originalFenceSource, "utf8")),
    canonicalSourceSha256:
      fixture?.canonicalSource === undefined
        ? null
        : sha256(Buffer.from(fixture.canonicalSource, "utf8")),
    sourceAdapterPolicy:
      fixture?.fenceLanguage === "zenuml" ? "zenuml-prefix-v1" : "mermaid-fence-lines-v1",
    sourceMarkdownSha256: fixture === undefined ? null : fileSha256(fixture.filePath),
    ...nativeBindingConfig,
  };
}

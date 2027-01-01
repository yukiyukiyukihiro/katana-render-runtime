import path from "node:path";
import { fileURLToPath } from "node:url";
import type { DiagramTheme } from "./diagram_theme";
import { type Fixture, FixtureRepository } from "./diagram_update_fixtures";
import type { BrowserHandle, PageHandle } from "./official-renderer-types";
import { SvgSourceFonts } from "./rasterize_svg_fonts";
import type { CliParsedOptions } from "./rasterize-svg-dir-cli-parsed-options";
import { waitForStrictSvgExternalImages } from "./strict-svg-external-images";
export function validateInputInventory(
  ctxOptions: CliParsedOptions,
  inputFiles: string[],
  fixtureMap: Map<string, Fixture>,
) {
  if (ctxOptions.referenceMode !== "strictVendorOriginal") return;
  const expectedFiles = [...fixtureMap.values()]
    .filter((fixture) => (fixture.originalFenceSource ?? "").trim() !== "")
    .map((fixture) => `${fixture.slug}.svg`);
  const missing = expectedFiles.filter((fileName) => !inputFiles.includes(fileName));
  const unexpected = inputFiles.filter(
    (fileName) => !fixtureMap.has(path.basename(fileName, ".svg")),
  );
  if (missing.length > 0 || unexpected.length > 0) {
    throw new Error(
      `Strict rasterization SVG inventory mismatch; missing=${missing.join(",")}; unexpected=${unexpected.join(",")}`,
    );
  }
}
export function loadFixtures(ctxOptions: CliParsedOptions): Map<string, Fixture> {
  if (ctxOptions.fixturesDir === undefined || ctxOptions.fixtureGlob === undefined) {
    return new Map();
  }
  const fixtures = new FixtureRepository(ctxOptions.fixturesDir)
    .list()
    .filter((fixture) => matchesFixtureGlob(fixture.fileName, ctxOptions.fixtureGlob ?? ""));
  if (fixtures.length === 0) throw new Error("Strict rasterization fixture inventory is empty");
  return new Map(fixtures.map((fixture) => [fixture.slug, fixture]));
}
export function runtimeAssetPaths(): string[] {
  const scriptDir = path.dirname(fileURLToPath(import.meta.url));
  return [
    path.join(scriptDir, "rasterize-svg-dir.ts"),
    path.join(scriptDir, "rasterize_svg_input.ts"),
    path.join(scriptDir, "rasterize_svg_fonts.ts"),
    path.join(scriptDir, "diagram_theme.ts"),
    path.join(scriptDir, "official-renderer.ts"),
    path.join(scriptDir, "official-reference-mode.ts"),
    path.join(scriptDir, "strict-svg-external-images.ts"),
    path.join(scriptDir, "native-render-provenance.ts"),
    path.join(scriptDir, "diagram_update_fixtures.ts"),
    path.resolve("package.json"),
    path.resolve("bun.lock"),
  ];
}
export function requireRasterSession(ctxOptions: CliParsedOptions) {
  if (ctxOptions.rasterSession === undefined)
    throw new Error("Strict candidate producer requires externally orchestrated raster session");
  return ctxOptions.rasterSession;
}
function matchesFixtureGlob(fileName: string, glob: string): boolean {
  const escaped = glob
    .replace(/[.+^${}()|[\]\\]/g, "\\$&")
    .replace(/\*/g, ".*")
    .replace(/\?/g, ".");
  return new RegExp(`^${escaped}$`).test(fileName);
}
export function currentBrowser(ctxBrowser: BrowserHandle | null): BrowserHandle {
  if (ctxBrowser === null) {
    throw new Error("Browser rasterizer is not started");
  }
  return ctxBrowser;
}
export function baseHtml(ctxTheme: DiagramTheme) {
  return rasterCaptureHtml(ctxTheme);
}
export function rasterCaptureHtml(theme: DiagramTheme): string {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;background:${theme.canvasBackground};color:${theme.text};color-scheme:${theme.colorScheme()};font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
#capture{display:flex;align-items:center;justify-content:center;overflow:hidden;padding:12px;box-sizing:border-box;background:${theme.canvasBackground}}
#diagram{max-width:100%;max-height:100%;display:flex;align-items:center;justify-content:center}
#diagram svg{max-width:100%;max-height:100%}
</style></head><body><div id="capture"><div id="diagram"></div></div></body></html>`;
}
export function installSourceFonts(page: PageHandle, svg: string): Promise<void> {
  return page.evaluate(async (urls) => {
    await Promise.all(
      urls.map(
        (url) =>
          new Promise<void>((resolve) => {
            const link = document.createElement("link");
            link.rel = "stylesheet";
            link.href = url;
            link.addEventListener("load", () => resolve(), { once: true });
            link.addEventListener("error", () => resolve(), { once: true });
            document.head.appendChild(link);
          }),
      ),
    );
  }, SvgSourceFonts.urls(svg));
}
export const SvgExternalImages = {
  waitUntilReady(page: PageHandle): Promise<void> {
    return waitForStrictSvgExternalImages(page);
  },
};

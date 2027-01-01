import fs from "node:fs";
import path from "node:path";
import { DiagramTheme } from "./diagram_theme";
import type { Fixture } from "./diagram_update_fixtures";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  requireNativeRenderInventory,
  type VerifiedNativeRenderBinding,
} from "./native-render-provenance";
import { PlaywrightLoader } from "./official-renderer";
import type { BrowserHandle } from "./official-renderer-types";
import { RasterProductionSession } from "./raster-production-session";
import { SvgRasterizeInput } from "./rasterize_svg_input";
import { rasterize } from "./rasterize-svg-dir-capture";
import {
  CliOptions,
  type CliParsedOptions,
  prepareOutputDir,
  SvgFixtureRepository,
} from "./rasterize-svg-dir-cli-parsed-options";
import {
  loadFixtures,
  requireRasterSession,
  runtimeAssetPaths,
  validateInputInventory,
} from "./rasterize-svg-dir-raster-capture-html";

export type { CliParsedOptions } from "./rasterize-svg-dir-cli-parsed-options";
export { rasterCaptureHtml } from "./rasterize-svg-dir-raster-capture-html";
export class SvgBrowserRasterizer {
  private browser: BrowserHandle | null = null;
  private theme: DiagramTheme;
  private nativeBindings = new Map<string, VerifiedNativeRenderBinding>();

  constructor(private options: CliParsedOptions) {
    this.theme = DiagramTheme.parse(options.theme);
  }

  async run() {
    prepareOutputDir(this.options);
    if (this.options.referenceMode === "strictVendorOriginal") {
      if (this.options.rasterSession === undefined) {
        if (!this.options.rasterSessionConfigPath || !this.options.rasterSessionConfigSha256)
          throw new Error(
            "Strict candidate raster producer requires external session config path and SHA",
          );
        this.options.rasterSession = RasterProductionSession.fromPinnedConfig(
          this.options.rasterSessionConfigPath,
          this.options.rasterSessionConfigSha256,
        );
      }
      const fixtures = loadFixtures(this.options),
        repository = new SvgFixtureRepository(this.options.inputDir);
      validateInputInventory(this.options, repository.list(), fixtures);
      const inventory = [...fixtures.values()]
        .filter((fixture) => (fixture.originalFenceSource ?? "").trim() !== "")
        .map((fixture) => fixture.slug)
        .sort();
      requireRasterSession(this.options).requireReady(
        "candidate",
        this.options.outputDir,
        inventory,
      );
      for (const fixture of fixtures.values())
        requireRasterSession(this.options).pinInput(
          path.resolve(fixture.filePath),
          Buffer.from(fixture.markdown),
        );
      if (this.options.nativeBindingsPath === undefined)
        throw new Error("Strict native binding is missing");
      requireRasterSession(this.options).pinInput(
        path.resolve(this.options.nativeBindingsPath),
        fs.readFileSync(this.options.nativeBindingsPath),
      );
      requireRasterSession(this.options).pinAssets(
        runtimeAssetPaths().map((filePath) => ({
          path: filePath,
          sha256: fileSha256(filePath),
        })),
      );
    }
    await this.start();
    try {
      await this.rasterizeAll(new SvgFixtureRepository(this.options.inputDir));
    } finally {
      await this.stop();
    }
    if (this.options.referenceMode === "strictVendorOriginal")
      requireRasterSession(this.options).finish();
  }

  private async start() {
    const { chromium } = await new PlaywrightLoader().load();
    this.browser = await chromium.launch({ headless: true });
    if (this.options.referenceMode === "strictVendorOriginal") {
      try {
        await requireRasterSession(this.options).observeBrowserBefore(this.browser);
      } catch (error) {
        await this.browser.close();
        throw error;
      }
    }
  }

  private async stop() {
    if (this.browser === null) return;
    try {
      if (this.options.referenceMode === "strictVendorOriginal")
        await requireRasterSession(this.options).observeBrowserEnd(this.browser);
    } finally {
      await this.browser.close();
      if (this.options.referenceMode === "strictVendorOriginal")
        requireRasterSession(this.options).markBrowserClosed();
    }
  }

  private async rasterizeAll(repository: SvgFixtureRepository) {
    const fixtureMap = loadFixtures(this.options);
    const inputFiles = repository.list();
    validateInputInventory(this.options, inputFiles, fixtureMap);
    if (this.options.referenceMode === "strictVendorOriginal") {
      if (this.options.nativeBindingsPath === undefined) {
        throw new Error("Strict rasterization has no native render binding receipt");
      }
      this.nativeBindings = requireNativeRenderInventory(
        this.options.nativeBindingsPath,
        [...fixtureMap.values()],
        this.options.inputDir,
      );
    }
    for (const fileName of inputFiles) {
      await rasterizeInputFile(
        this.options,
        this.browser,
        this.theme,
        this.nativeBindings,
        repository,
        fileName,
        fixtureMap,
      );
    }
  }
}
async function rasterizeInputFile(
  ctxOptions: CliParsedOptions,
  ctxBrowser: BrowserHandle | null,
  ctxTheme: DiagramTheme,
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  repository: SvgFixtureRepository,
  fileName: string,
  fixtureMap: Map<string, Fixture>,
) {
  const svg = repository.read(fileName);
  if (ctxOptions.referenceMode === "strictVendorOriginal") {
    requireRasterSession(ctxOptions).pinInput(
      path.resolve(ctxOptions.inputDir, fileName),
      Buffer.from(svg),
    );
  }
  const fixture = fixtureMap.get(path.basename(fileName, ".svg"));
  if (fixture !== undefined && (fixture.originalFenceSource ?? "").trim() === "") {
    console.log(`skipped empty fixture ${fixture.slug}`);
    return;
  }
  if (ctxOptions.referenceMode === "strictVendorOriginal" && fixture === undefined) {
    throw new Error(`Strict rasterization has no source fixture for ${fileName}`);
  }
  const input = new SvgRasterizeInput(svg);
  if (!input.shouldRasterize()) {
    if (ctxOptions.referenceMode === "strictVendorOriginal") {
      throw new Error(`Strict rasterization input is not SVG: ${fileName}`);
    }
    console.log(`skipped ${fileName}`);
    return;
  }
  const renderedSvgInput =
    ctxOptions.referenceMode === "strictVendorOriginal" ? svg : input.browserInnerHtml();
  await rasterize(
    ctxBrowser,
    ctxTheme,
    ctxOptions,
    ctxNativeBindings,
    fileName,
    svg,
    renderedSvgInput,
    fixture,
  );
}
if (import.meta.main)
  new SvgBrowserRasterizer(CliOptions.parse(process.argv.slice(2))).run().catch((error: Error) => {
    console.error(error.message);
    process.exit(1);
  });

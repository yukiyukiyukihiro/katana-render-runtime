import fs from "node:fs";
import path from "node:path";
import { DiagramTheme } from "./diagram_theme";
import { assertReferenceScope } from "./official-reference-mode";
import { capture, setPrimarySvg } from "./official-renderer-capture";
import { writeRenderProvenance } from "./official-renderer-capture-config";
import { OfficialRendererDeterminism } from "./official-renderer-determinism";
import {
  installModeRuntime,
  installStorage,
} from "./official-renderer-install-svg-transform-bounds";
import {
  configSourcePaths,
  isStrictMode,
  PlaywrightLoader,
  type RendererOptions,
  type RenderFixture,
  requireRasterSession,
  rethrowLaunchError,
} from "./official-renderer-options";
import { primaryStageForReferenceMode, primarySvgForStages } from "./official-renderer-provenance";
import {
  matchesClassDiagram,
  renderSvg,
  validateRenderedStages,
} from "./official-renderer-render-svg";
import type { BrowserHandle, PageHandle } from "./official-renderer-types";
import { assignStrictSvg, prepareStrictSvgCapture } from "./raster-capture-observation";
export class OfficialMermaidRenderer {
  private browser: BrowserHandle | null = null;
  private options: RendererOptions;
  private theme: DiagramTheme;
  private rasterInventory: string[] | null = null;

  constructor(options: RendererOptions) {
    this.options = options;
    this.theme = DiagramTheme.parse(options.theme);
  }

  prepareRasterInputs(
    fixtures: Array<{
      slug: string;
      filePath: string;
      markdown: string;
      originalFenceSource?: string;
    }>,
  ) {
    if (!isStrictMode(this.options)) return;
    const session = requireRasterSession(this.options);
    this.rasterInventory = fixtures
      .filter((fixture) => (fixture.originalFenceSource ?? "").trim() !== "")
      .map((fixture) => fixture.slug)
      .sort();
    for (const fixture of fixtures)
      session.pinInput(path.resolve(fixture.filePath), Buffer.from(fixture.markdown));
  }

  finishRasterReceipt() {
    if (isStrictMode(this.options)) return requireRasterSession(this.options).finish();
  }

  async start() {
    if (isStrictMode(this.options)) {
      if (this.rasterInventory === null)
        throw new Error("Strict official raster source inventory is not prepared");
      requireRasterSession(this.options).requireReady(
        "official",
        this.options.outputDir,
        this.rasterInventory,
      );
      for (const filePath of [
        this.options.mermaidJs,
        this.options.mermaidZenumlJs,
        ...configSourcePaths(true),
      ]) {
        requireRasterSession(this.options).pinInput(
          path.resolve(filePath),
          fs.readFileSync(filePath),
        );
      }
    }
    const { chromium } = await new PlaywrightLoader().load();
    this.browser = await chromium
      .launch({ headless: true })
      .catch((error) => rethrowLaunchError(error));
    if (isStrictMode(this.options)) {
      try {
        await requireRasterSession(this.options).observeBrowserBefore(this.browser);
      } catch (error) {
        await this.browser.close();
        throw error;
      }
    }
  }

  async stop() {
    if (this.browser === null) return;
    try {
      if (isStrictMode(this.options))
        await requireRasterSession(this.options).observeBrowserEnd(this.browser);
    } finally {
      await this.browser.close();
      if (isStrictMode(this.options)) requireRasterSession(this.options).markBrowserClosed();
    }
  }

  async render(fixture: RenderFixture) {
    assertReferenceScope(this.options.referenceMode, this.options.referenceScope);
    if (
      this.options.referenceMode === "strictVendorOriginal" &&
      (fixture.originalFenceSource === undefined || fixture.canonicalSource === undefined)
    ) {
      throw new Error(`Strict reference requires original fence bytes: ${fixture.slug}`);
    }
    const page = await this.newPage();
    try {
      await this.renderPage(page, fixture);
    } finally {
      await page.close();
    }
  }

  private newPage(): Promise<PageHandle> {
    return this.currentBrowser().newPage({
      viewport: { width: 1520, height: 845 },
      deviceScaleFactor: 1,
    });
  }

  private async renderPage(page: PageHandle, fixture: RenderFixture) {
    await page.setContent(this.baseHtml(), { waitUntil: "load" });
    await installStorage(page);
    await OfficialRendererDeterminism.install(page);
    await installModeRuntime(this.options, page);
    const strict = isStrictMode(this.options);
    const stages = await renderSvg(this.options, this.theme, page, fixture);
    validateRenderedStages(this.options, fixture, stages);
    const primarySvg =
      primaryStageForReferenceMode(this.options.referenceMode, stages.diagramType) === "rawMermaid"
        ? stages.rawSvg
        : primarySvgForStages(stages);
    const provenancePath = writeRenderProvenance(this.options, this.theme, fixture, stages, strict);
    if (strict) {
      const capturePage = await this.newPage();
      try {
        await capturePage.setContent(this.baseHtml(), { waitUntil: "load" });
        await prepareStrictSvgCapture(capturePage, primarySvg);
        const loadedSvg = await assignStrictSvg(capturePage, primarySvg);
        await capture(
          this.options,
          this.theme,
          capturePage,
          fixture,
          primarySvg,
          true,
          provenancePath,
          true,
          loadedSvg,
        );
      } finally {
        await capturePage.close();
      }
      return;
    }
    await setPrimarySvg(page, primarySvg);
    await capture(
      this.options,
      this.theme,
      page,
      fixture,
      primarySvg,
      matchesClassDiagram(stages.diagramType),
      provenancePath,
      false,
      null,
    );
  }

  private currentBrowser(): BrowserHandle {
    if (this.browser === null) {
      throw new Error("Official Mermaid renderer is not started");
    }
    return this.browser;
  }

  baseHtml() {
    return `<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;background:${this.theme.canvasBackground};color:${this.theme.text};color-scheme:${this.theme.colorScheme()};font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
#capture{display:flex;align-items:center;justify-content:center;overflow:hidden;padding:12px;box-sizing:border-box;background:${this.theme.canvasBackground}}
#diagram{max-width:100%;max-height:100%;display:flex;align-items:center;justify-content:center}
#diagram svg{max-width:100%;max-height:100%}
</style></head><body><div id="capture"><div id="diagram"></div></div></body></html>`;
  }
}

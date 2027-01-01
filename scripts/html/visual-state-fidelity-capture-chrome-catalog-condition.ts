import path from "node:path";
import type { chromium, Page } from "playwright";
import type { DynamicViewport } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import {
  awaitChromeFontsReady,
  type ChromeFontReadiness,
  type ChromeResourceProvenance,
  captureChromePlatformFonts,
} from "./visual-state-fidelity-capture-chrome-platform-fonts";
import { catalogOperationSpec } from "./visual-state-fidelity-catalog-operation-spec";
import type { ChromeFontObservation } from "./visual-state-fidelity-chrome-font-identity-request";
import { ChromeResourceBodyCollector } from "./visual-state-fidelity-chrome-resource-body-collector";
import { performChromeCatalogOperation } from "./visual-state-fidelity-copy-catalog-stage90receipt";
import {
  inspectAsyncBoundary,
  inspectDecorationBoundary,
  inspectDynamicDomBoundary,
  inspectEventsBoundary,
  inspectInputBoundary,
  inspectNavigationBoundary,
  inspectObserversBoundary,
} from "./visual-state-fidelity-inspect-decoration-boundary";
import {
  inspectLayoutBoundary,
  inspectTableBoundary,
  inspectTypographyBoundary,
  readChromeCatalogState,
} from "./visual-state-fidelity-inspect-typography-boundary";
export async function captureChromeCatalogCondition(
  browser: Awaited<ReturnType<typeof chromium.launch>>,
  entry: CatalogCase,
  state: string,
  output: string,
  viewport: DynamicViewport & { scale: number },
  conditionId: string,
  sourceSha256: string,
): Promise<{
  state: JsonValue;
  boundary: JsonValue;
  resourceProvenance: ChromeResourceProvenance;
  fontIdentityObservation: ChromeFontObservation;
  fontReadiness: ChromeFontReadiness;
}> {
  const page = await browser.newPage({
    viewport: { width: viewport.width, height: viewport.height },
    deviceScaleFactor: viewport.scale,
  });
  const resources = new ChromeResourceBodyCollector(page, conditionId, sourceSha256, output);
  try {
    const fixture = path.resolve("tests/fixtures/html", entry.fixture);
    await page.goto(`file://${fixture}`, { waitUntil: "networkidle" });
    await performChromeCatalogOperation(page, entry, state);
    const fontReadiness = await awaitChromeFontsReady(page);
    const fontIdentityObservation = await captureChromePlatformFonts(page);
    const spec = catalogOperationSpec(entry, state);
    const actualState = await readChromeCatalogState(page, spec.expression);
    const boundary = await inspectChromeCatalogBoundary(page, entry.id, state, viewport);
    await page.screenshot({ path: output, fullPage: false });
    const resourceUrls = await page.evaluate(() =>
      performance.getEntriesByType("resource").map((entry) => entry.name),
    );
    const resourceProvenance = await resources.finish(resourceUrls);
    return {
      state: actualState as JsonValue,
      boundary,
      resourceProvenance,
      fontIdentityObservation,
      fontReadiness,
    };
  } finally {
    await page.close();
  }
}
export async function inspectChromeCatalogBoundary(
  page: Page,
  caseId: string,
  state: string,
  viewport: DynamicViewport,
): Promise<JsonValue> {
  const args = { state, width: viewport.width };
  switch (caseId) {
    case "typography":
      return page.evaluate(inspectTypographyBoundary, args);
    case "layout":
      return page.evaluate(inspectLayoutBoundary, args);
    case "table":
      return page.evaluate(inspectTableBoundary, args);
    case "decoration":
      return page.evaluate(inspectDecorationBoundary, args);
    case "navigation":
      return page.evaluate(inspectNavigationBoundary, args);
    case "input-state":
      return page.evaluate(inspectInputBoundary, args);
    case "dynamic-dom":
      return page.evaluate(inspectDynamicDomBoundary, args);
    case "events":
      return page.evaluate(inspectEventsBoundary, args);
    case "async":
      return page.evaluate(inspectAsyncBoundary, args);
    case "observers":
      return page.evaluate(inspectObserversBoundary, args);
    case "resources":
      return page.evaluate(inspectResourcesBoundary, args);
    default:
      throw new Error(`No Chrome boundary inspector for ${caseId}`);
  }
}
function inspectResourcesBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown resources state: ${state}`);
  const image = document.querySelector<HTMLImageElement>("#pixel");
  const output = document.querySelector("#state")?.textContent;
  const fonts = document.documentElement.dataset.fonts;
  if (
    image?.complete !== true ||
    image.naturalWidth !== 1 ||
    image.naturalHeight !== 1 ||
    !image.currentSrc.startsWith("data:image/gif;base64,") ||
    output !== "loaded" ||
    fonts !== "ready" ||
    document.fonts.status !== "loaded"
  )
    throw new Error("Image resource and font-ready boundary missing");
  return { imageLoaded: true, naturalWidth: image.naturalWidth, fonts };
}

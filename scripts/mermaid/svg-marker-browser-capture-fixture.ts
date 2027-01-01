import fs from "node:fs";
import type { Page } from "playwright";
import { waitForStrictSvgExternalImages } from "./strict-svg-external-images";
import {
  type CaptureCase,
  captureSizedSvg,
  fixturePath,
  hash,
  ORIGIN,
  type Pin,
  VIEWPORT_HEIGHT,
  WIDTH,
} from "./svg-marker-browser-capture-inventory";
export async function captureMarkerFixture(
  page: Page,
  root: string,
  entry: Pick<CaptureCase, "input" | "inputSha256" | "upstreamPngSha256"> &
    Partial<Pick<CaptureCase, "requestedWidth" | "requestedHeight">>,
) {
  const width = entry.requestedWidth ?? WIDTH;
  const height = entry.requestedHeight ?? VIEWPORT_HEIGHT;
  const source = fs.readFileSync(fixturePath(root, entry.input));
  if (hash(source) !== entry.inputSha256) throw new Error("SVG input SHA differs");
  const fontPath = fixturePath(root, "fonts/NotoSans-Regular.ttf");
  const font = fs.readFileSync(fontPath);
  const resources: Pin[] = [];
  const rejected: string[] = [];
  const mainUrl = `${ORIGIN}/${entry.input}`;
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    try {
      if (url.origin !== ORIGIN || url.search || url.hash || route.request().method() !== "GET") {
        throw new Error("unexpected network request");
      }
      if (url.href === mainUrl) {
        const body = `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:transparent}#diagram,#diagram>svg{width:${width}px;height:${height}px;display:block}</style><div id="diagram">${source.toString("utf8")}</div>`;
        await route.fulfill({ status: 200, contentType: "text/html", body });
      } else {
        const relative = decodeURIComponent(url.pathname.slice(1));
        const resource = fs.readFileSync(fixturePath(root, relative));
        if (!relative.startsWith("resources/")) throw new Error("unexpected SVG resource");
        resources.push({ path: relative, sha256: hash(resource) });
        await route.fulfill({ status: 200, contentType: "image/svg+xml", body: resource });
      }
    } catch (error) {
      rejected.push(error instanceof Error ? error.message : "invalid request");
      await route.abort();
    }
  });
  try {
    await page.goto(mainUrl, { waitUntil: "load" });
    const fontLoaded = await page.evaluate(async (base64) => {
      const bytes = Uint8Array.from(atob(base64), (character) => character.charCodeAt(0));
      const face = await new FontFace("Noto Sans", bytes).load();
      document.fonts.add(face);
      await document.fonts.ready;
      return face.status === "loaded" && document.fonts.check('8px "Noto Sans"', "Text");
    }, font.toString("base64"));
    if (!fontLoaded) throw new Error("Noto Sans fixture font did not load");
    await waitForStrictSvgExternalImages(page);
    if (rejected.length) throw new Error(`fixture request rejected: ${rejected.join(", ")}`);
    const png = await captureSizedSvg(page, width, height);
    if (hash(fs.readFileSync(fixturePath(root, entry.input))) !== entry.inputSha256) {
      throw new Error("SVG input changed during capture");
    }
    for (const resource of resources) {
      if (hash(fs.readFileSync(fixturePath(root, resource.path))) !== resource.sha256) {
        throw new Error("SVG resource changed during capture");
      }
    }
    if (hash(fs.readFileSync(fontPath)) !== hash(font))
      throw new Error("fixture font changed during capture");
    return {
      png,
      resources,
      font: { path: "fonts/NotoSans-Regular.ttf", sha256: hash(font) },
      fontLoaded,
    };
  } finally {
    await page.unroute("**/*");
  }
}

import { MermaidRuntimeScripts } from "./official-renderer-i18n";
import { isStrictMode, type RendererOptions } from "./official-renderer-options";
import type { MermaidI18nWindow, PageHandle } from "./official-renderer-types";
export async function installModeRuntime(ctxOptions: RendererOptions, page: PageHandle) {
  const strict = isStrictMode(ctxOptions);
  if (!strict) await installRuntime(page);
  await page.addScriptTag({ path: ctxOptions.mermaidJs });
  await page.addScriptTag({ path: ctxOptions.mermaidZenumlJs });
  if (!strict) await page.addScriptTag({ path: MermaidRuntimeScripts.zenumlBridgePath() });
}
async function installRuntime(page: PageHandle) {
  await installSvgTransformBoundsBridge(page);
  for (const scriptPath of MermaidRuntimeScripts.paths()) {
    await page.addScriptTag({ path: scriptPath });
  }
  await page.evaluate(() => {
    (window as MermaidI18nWindow).__katanaOfficialReference = true;
  });
}
export function installStorage(page: PageHandle): Promise<void> {
  return page.evaluate(() => {
    const storage = () => {
      const values = new Map<string, string>();
      return {
        get length() {
          return values.size;
        },
        clear() {
          values.clear();
        },
        getItem(key: string) {
          return values.get(String(key)) ?? null;
        },
        key(index: number) {
          return Array.from(values.keys()).at(index) ?? null;
        },
        removeItem(key: string) {
          values.delete(String(key));
        },
        setItem(key: string, value: string) {
          values.set(String(key), String(value));
        },
      };
    };
    Object.defineProperty(window, "localStorage", { value: storage(), configurable: true });
    Object.defineProperty(window, "sessionStorage", { value: storage(), configurable: true });
  });
}
export async function installSvgTransformBoundsBridge(page: PageHandle): Promise<void> {
  await page.evaluate(() => {
    const host = window as MermaidI18nWindow;
    if (host.__katanaTransformSvgBox !== undefined) {
      throw new Error("SVG transform bounds bridge is already registered");
    }
    host.__katanaTransformSvgBox = (transform, x, y, width, height) => {
      if (![x, y, width, height].every(Number.isFinite) || width < 0 || height < 0) {
        throw new Error("SVG transform bounds input must be finite and non-negative");
      }
      const element = document.createElementNS("http://www.w3.org/2000/svg", "g");
      element.setAttribute("transform", transform);
      const transformList = element.transform.baseVal;
      if (transformList.numberOfItems === 0) return { x, y, width, height };
      const consolidated = transformList.consolidate();
      if (consolidated === null) return { x, y, width, height };
      const sourceMatrix = consolidated.matrix;
      const matrix = new DOMMatrix([
        sourceMatrix.a,
        sourceMatrix.b,
        sourceMatrix.c,
        sourceMatrix.d,
        sourceMatrix.e,
        sourceMatrix.f,
      ]);
      const points = [
        matrix.transformPoint(new DOMPoint(x, y)),
        matrix.transformPoint(new DOMPoint(x + width, y)),
        matrix.transformPoint(new DOMPoint(x, y + height)),
        matrix.transformPoint(new DOMPoint(x + width, y + height)),
      ];
      const coordinates = points.flatMap((point) => [point.x, point.y]);
      if (!coordinates.every(Number.isFinite)) {
        throw new Error("SVG transformed bounds must be finite");
      }
      const left = Math.min(...points.map((point) => point.x));
      const top = Math.min(...points.map((point) => point.y));
      const right = Math.max(...points.map((point) => point.x));
      const bottom = Math.max(...points.map((point) => point.y));
      return { x: left, y: top, width: right - left, height: bottom - top };
    };
  });
}

import type { Page } from "playwright";
import type { DYNAMIC_VIEWPORTS } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import { loadFeatureCatalog } from "./feature-catalog";
import type { ScoreReport } from "./reference-capture";
import {
  INPUT_STATE_FIXTURE,
  INPUT_STATE_OPERATIONS,
  type InputStateOperation,
  STATE_EXPRESSION,
  type VisualStateSpec,
} from "./visual-state-fidelity-chrome-font-identity-request";

function visualExpression(selector: string): string {
  const quoted = JSON.stringify(selector);
  return `(()=>{const e=document.querySelector(${quoted});if(!e)return null;return {tag:e.tagName,text:e.textContent||"",id:e.id||"",role:e.getAttribute("role"),ariaSelected:e.getAttribute("aria-selected"),ariaExpanded:e.getAttribute("aria-expanded"),hidden:e.hidden,disabled:e.disabled===true,value:typeof e.value==="string"?e.value:null,children:Array.from(e.children).map(c=>c.tagName)}})()`;
}
function visualSpec(caseId: string, state: string, targetSelector: string): VisualStateSpec {
  const operationKind =
    caseId === "input-state"
      ? `input-state-${state === "filled" ? "filled-save" : state === "focus-visible" ? "focus-visible-tab" : state === "disabled" ? "disabled-observe" : state}`
      : caseId === "navigation"
        ? state === "all-toc-links"
          ? "navigation-all-pointer-clicks"
          : "navigation-pointer-click"
        : "load-and-observe-target";
  return {
    caseId,
    state,
    targetSelector,
    operationKind,
    expression: visualExpression(targetSelector),
  };
}
/** Fixed visual-state boundaries; input/script cases are supplied by the feature catalog. */
export const VISUAL_STATE_SPECS: VisualStateSpec[] = [
  visualSpec("typography", "ja-en-mixed", ".mixed"),
  visualSpec("typography", "fractional-metrics", ".mixed"),
  visualSpec("typography", "nowrap", ".nowrap"),
  visualSpec("typography", "long-line", "#long-line"),
  visualSpec("layout", "narrow-viewport", ".flex"),
  visualSpec("layout", "multi-column", ".grid"),
  visualSpec("layout", "min-content", "#min-content"),
  visualSpec("table", "long-status", ".badge"),
  visualSpec("table", "collapsed-border", "table"),
  visualSpec("table", "rich-cell", "tbody"),
  visualSpec("navigation", "top", "#toc-a"),
  visualSpec("navigation", "middle", "#toc-b"),
  visualSpec("navigation", "bottom", "#toc-c"),
  visualSpec("navigation", "all-toc-links", ".sidebar .toc-item[href^='#']"),
  visualSpec("input-state", "empty", "#name"),
  visualSpec("input-state", "filled", "#name"),
  visualSpec("input-state", "selected", "#tab-advanced"),
  visualSpec("input-state", "expanded", "#accordion"),
  visualSpec("input-state", "disabled", "#disabled"),
  visualSpec("input-state", "focus-visible", "#name"),
  visualSpec("decoration", "stacked", ".alert"),
  visualSpec("decoration", "clipped", ".overlay"),
  visualSpec("decoration", "translucent", ".overlay"),
];
export function stableJson(value: JsonValue): string {
  if (Array.isArray(value)) return `[${value.map(stableJson).join(",")}]`;
  if (typeof value === "object" && value !== null) {
    return `{${Object.entries(value)
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([key, item]) => `${JSON.stringify(key)}:${stableJson(item)}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}
export function captureReport(value: JsonValue): { capturePath: string; htmlSha256: string } {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value) ||
    typeof value.capturePath !== "string" ||
    typeof value.htmlSha256 !== "string"
  ) {
    throw new Error("invalid KRR visual capture report");
  }
  return { capturePath: value.capturePath, htmlSha256: value.htmlSha256 };
}
export interface VisualStateResult {
  operation: InputStateOperation;
  viewport: { width: number; height: number };
  score: ScoreReport;
  stateMatches: boolean;
  passed: boolean;
  chromePath: string;
  krrPath: string;
}
export async function applyChromeOperation(
  page: Page,
  operation: InputStateOperation,
): Promise<void> {
  if (operation === "filled") {
    await page.locator("#name").click();
    await page.locator("#name").fill("架空の名称");
    await page.locator("#save").click();
  } else if (operation === "selected") {
    await page.locator("#tab-advanced").click();
  } else if (operation === "expanded") {
    await page.locator("#accordion").click();
  } else if (operation === "focus-visible") {
    await page.keyboard.press("Tab");
  }
}
export async function captureChromeState(
  page: Page,
  operation: InputStateOperation,
  viewport: (typeof DYNAMIC_VIEWPORTS)[number],
  output: string,
): Promise<JsonValue> {
  await page.setViewportSize(viewport);
  await page.goto(`file://${INPUT_STATE_FIXTURE}`, { waitUntil: "networkidle" });
  await applyChromeOperation(page, operation);
  const state = await page.evaluate((expression) => {
    const script = document.createElement("script");
    script.textContent = `globalThis.__krrVisualState = (${expression});`;
    document.head.append(script);
    const stateGlobal = globalThis as typeof globalThis & { __krrVisualState?: JsonValue };
    const value = stateGlobal.__krrVisualState ?? null;
    delete stateGlobal.__krrVisualState;
    script.remove();
    return value;
  }, STATE_EXPRESSION);
  await page.screenshot({ path: output, fullPage: false });
  return state;
}
export function assertInputStateCatalogCoverage(): void {
  const catalogCase = loadFeatureCatalog().visualAspects.find(
    (entry) => entry.id === "input-state",
  );
  if (!catalogCase) throw new Error("input-state is missing from the feature catalog");
  if (stableJson(catalogCase.boundaryStates ?? []) !== stableJson([...INPUT_STATE_OPERATIONS])) {
    throw new Error("input-state operations do not cover catalog boundary states");
  }
}

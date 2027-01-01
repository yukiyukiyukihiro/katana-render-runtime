import fs from "node:fs";
import path from "node:path";
import type { Page } from "playwright";
import { applyEventsInteraction } from "./dynamic-events";
import { captureKrrState, type DynamicViewport } from "./dynamic-fidelity-capture-krr-state";
import { assertExpectedStateMatches, type JsonValue, specForDynamicCase } from "./dynamic-state";
import { type CatalogCase, loadFeatureCatalog, readExpectedState } from "./feature-catalog";
import type { ScoreReport } from "./reference-capture";
export async function captureChromeState(
  page: Page,
  entry: CatalogCase,
  output: string,
  viewport: DynamicViewport,
): Promise<JsonValue> {
  const fixture = path.resolve("tests/fixtures/html", entry.fixture);
  const spec = specForDynamicCase(entry.id);
  await page.setViewportSize(viewport);
  await page.goto(`file://${fixture}`, { waitUntil: "networkidle" });
  if (entry.id === "events") {
    await applyEventsInteraction(page);
  }
  await waitForDynamicState(page, entry.id);
  const state = (await page.evaluate((expression) => {
    const script = document.createElement("script");
    script.textContent = `globalThis.__krrCatalogState = (${expression});`;
    document.head.append(script);
    const value =
      (globalThis as typeof globalThis & { __krrCatalogState?: JsonValue }).__krrCatalogState ??
      null;
    delete (globalThis as typeof globalThis & { __krrCatalogState?: JsonValue }).__krrCatalogState;
    script.remove();
    return value;
  }, spec.expression)) as JsonValue;
  const expected = readExpectedState(fixture, entry.expectedStateId);
  assertExpectedStateMatches(expected, state);
  await page.screenshot({ path: output, fullPage: false });
  return state;
}
async function waitForDynamicState(page: Page, caseId: string): Promise<void> {
  await page.waitForFunction(() => document.readyState === "complete");
  const selectors: Record<string, string> = {
    async: "#state",
    observers: "#state",
    resources: "#state",
  };
  const selector = selectors[caseId];
  if (!selector) return;
  await page.waitForFunction((target) => {
    const text = document.querySelector(target)?.textContent ?? "";
    return target === "#state" && text !== "" && text !== "initial" && text !== "waiting";
  }, selector);
}
export function runDynamicStates(
  binary: string,
  outputDirectory: string,
): Array<{ caseId: string; passed: boolean; error?: string }> {
  fs.mkdirSync(outputDirectory, { recursive: true });
  const results = loadFeatureCatalog().scriptCases.map((entry) => {
    const fixture = path.resolve("tests/fixtures/html", entry.fixture);
    const spec = specForDynamicCase(entry.id);
    try {
      const actual = captureKrrState(
        binary,
        fixture,
        spec.expression,
        path.join(outputDirectory, `${entry.id}.json`),
        entry.id,
      );
      assertExpectedStateMatches(readExpectedState(fixture, entry.expectedStateId), actual);
      return { caseId: entry.id, passed: true };
    } catch (error) {
      return { caseId: entry.id, passed: false, error: String(error) };
    }
  });
  fs.writeFileSync(
    path.join(outputDirectory, "results.json"),
    `${JSON.stringify(results, null, 2)}\n`,
  );
  return results;
}
export interface DynamicFidelityResult {
  caseId: string;
  sourceSha256: string;
  viewport: { width: number; height: number };
  score: ScoreReport;
  passed: boolean;
  chromePath: string;
  krrPath: string;
}

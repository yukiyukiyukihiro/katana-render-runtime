import path from "node:path";
import type { Page } from "playwright";
import { expect } from "playwright/test";
import { applyEventsInteraction } from "./dynamic-events";
import type { DYNAMIC_VIEWPORTS } from "./dynamic-fidelity";
import { assertExpectedStateMatches, type JsonValue, specForDynamicCase } from "./dynamic-state";
import { type FeatureCaseResult, type FeatureCatalog, readExpectedState } from "./feature-catalog";
import { inspectChromeCatalogBoundary } from "./visual-state-fidelity";
export const root = path.resolve("tests/fixtures/html");
export const tocSelectorFixture = path.resolve(
  "tests/fixtures/html-harness/toc-selector-contract.html",
);
export function passedFeatureResults(catalog: FeatureCatalog): FeatureCaseResult[] {
  return [...catalog.visualAspects, ...catalog.scriptCases].map((entry) => ({
    caseId: entry.id,
    status: "passed",
    features: Object.fromEntries(entry.features.map((feature) => [feature, "passed"])),
  }));
}
export async function evaluateDynamicFixture(
  page: Page,
  entry: { id: string; fixture: string; expectedStateId?: string },
  viewport: (typeof DYNAMIC_VIEWPORTS)[number],
): Promise<void> {
  const fixture = path.resolve(root, entry.fixture);
  const expected = readExpectedState(fixture, entry.expectedStateId ?? "expected-state");
  const spec = specForDynamicCase(entry.id);
  expect(spec.expression).toContain("document");
  await page.setViewportSize({ width: viewport.width, height: viewport.height });
  await page.goto(`file://${fixture}`, { waitUntil: "networkidle" });
  if (entry.id === "events") {
    await applyEventsInteraction(page);
  }
  await page.waitForFunction(() => document.readyState === "complete");
  if (entry.id === "observers")
    await page.waitForFunction(() =>
      document.querySelector("#state")?.textContent?.includes("mutation"),
    );
  if (entry.id === "resources")
    await page.waitForFunction(
      () =>
        document.querySelector("#state")?.textContent === "loaded" &&
        document.documentElement.dataset.fonts === "ready",
    );
  if (entry.id === "async")
    await page.waitForFunction(() =>
      document.querySelector("#state")?.textContent?.includes("timer"),
    );
  const state = (await page.evaluate((expression) => {
    const script = document.createElement("script");
    script.textContent = `globalThis.__krrCatalogState = (${expression});`;
    document.head.append(script);
    script.remove();
    const stateGlobal = globalThis as typeof globalThis & { __krrCatalogState?: JsonValue };
    const value = stateGlobal.__krrCatalogState ?? null;
    delete stateGlobal.__krrCatalogState;
    return value;
  }, spec.expression)) as JsonValue;
  assertExpectedStateMatches(expected, state);
  expect(
    await inspectChromeCatalogBoundary(page, entry.id, "expected-state", viewport),
  ).toBeDefined();
}

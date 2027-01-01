import fs from "node:fs";
import path from "node:path";
import type { Page } from "playwright";
import { parseChromeObserverFontFaces } from "./chromium-observer-font-pins";
import { applyEventsInteraction } from "./dynamic-events";
import type { JsonValue } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import {
  type ChromeFontIdentityCapture,
  type InputStateOperation,
  jsonRecord,
} from "./visual-state-fidelity-chrome-font-identity-request";
import { sameJson, sha256Bytes } from "./visual-state-fidelity-filter-observer-reusable-conditions";
import { jsonResourceFiles, jsonSelectedFonts } from "./visual-state-fidelity-json-resource-files";
import {
  type CatalogStage90ResumeState,
  jsonText,
} from "./visual-state-fidelity-observation-manifest";
import { applyChromeOperation } from "./visual-state-fidelity-specs";

function assertReusableRowsMatch(
  finalized: Record<string, JsonValue>,
  observation: Record<string, JsonValue>,
  conditionId: string,
): void {
  for (const key of [
    "conditionId",
    "caseId",
    "state",
    "operationKind",
    "targetSelector",
    "viewport",
    "sourceSha256",
    "binarySha256",
    "chromePath",
    "chromeSha256",
    "krrReportPath",
    "krrReportSha256",
    "resourceProvenance",
    "fontIdentityObservation",
    "observerFaces",
  ])
    if (!sameJson(finalized[key] ?? null, observation[key] ?? null))
      throw new Error(`prior observation differs from finalized row: ${conditionId}`);
}
export function copyCatalogStage90Receipt(
  sourcePath: string,
  destinationPath: string,
  expectedSha256: string,
): string {
  const bytes = fs.readFileSync(sourcePath);
  const actualSha256 = sha256Bytes(bytes);
  if (actualSha256 !== expectedSha256) throw new Error("prior Chrome receipt changed");
  fs.writeFileSync(destinationPath, bytes, { flag: "wx" });
  return actualSha256;
}
export function reusedCatalogCondition(
  prior: CatalogStage90ResumeState,
  conditionId: string,
  outputDirectory: string,
): { condition: JsonValue; fontIdentityRequest: ChromeFontIdentityCapture } {
  const finalizedValue = prior.finalizedById.get(conditionId);
  const observationValue = prior.observationById.get(conditionId);
  if (!finalizedValue || !observationValue)
    throw new Error(`reusable catalog condition evidence is missing: ${conditionId}`);
  const finalized = jsonRecord(finalizedValue, "prior finalized condition");
  const observation = jsonRecord(observationValue, "prior observation condition");
  assertReusableRowsMatch(finalized, observation, conditionId);
  const oldReceiptPath = jsonText(observation.chromeReceiptPath, "prior Chrome receipt path");
  const label = conditionId.replace(/[^a-zA-Z0-9.-]+/g, "_");
  const freshReceiptPath = path.join(outputDirectory, `${label}-chrome-receipt.json`);
  const freshReceiptSha256 = copyCatalogStage90Receipt(
    oldReceiptPath,
    freshReceiptPath,
    jsonText(observation.chromeReceiptSha256, "prior Chrome receipt SHA"),
  );
  const condition = {
    ...observation,
    chromeReceiptPath: freshReceiptPath,
    chromeReceiptSha256: freshReceiptSha256,
    status: "unverified",
  } as unknown as JsonValue;
  return {
    condition,
    fontIdentityRequest: catalogFontIdentityCapture(observation, conditionId),
  };
}
export function requireResumeState(
  state: CatalogStage90ResumeState | undefined,
): CatalogStage90ResumeState {
  if (!state) throw new Error("catalog resume state is missing");
  return state;
}
export function catalogFontIdentityCapture(
  row: Record<string, JsonValue>,
  conditionId: string,
): ChromeFontIdentityCapture {
  const observation = jsonRecord(row.fontIdentityObservation, "prior font observation");
  const resources = jsonRecord(row.resourceProvenance, "prior resource provenance");
  const observerFaces = parseChromeObserverFontFaces(row.observerFaces);
  return {
    conditionId,
    selectedFonts: jsonSelectedFonts(observation.selectedFonts),
    resourceFiles: jsonResourceFiles(resources.requests),
    ...(observerFaces.length > 0 && { observerFaces }),
  };
}
export async function performChromeCatalogOperation(
  page: Page,
  entry: CatalogCase,
  state: string,
): Promise<void> {
  if (entry.mode === "script") {
    if (entry.id === "events") await applyEventsInteraction(page);
    await waitForCatalogDynamicState(page, entry.id);
    return;
  }
  if (entry.id === "input-state") {
    await applyChromeOperation(page, state as InputStateOperation);
    return;
  }
  if (entry.id !== "navigation") return;
  const destinations =
    state === "all-toc-links"
      ? ["a", "b", "c"]
      : [state === "top" ? "a" : state === "middle" ? "b" : "c"];
  for (const destination of destinations) {
    await page.locator(`.toc-item[href="#${destination}"]`).click();
    await page.evaluate(
      () =>
        new Promise<void>((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
        ),
    );
  }
}
async function waitForCatalogDynamicState(page: Page, caseId: string): Promise<void> {
  await page.waitForFunction(() => document.readyState === "complete");
  if (["async", "observers", "resources"].includes(caseId)) {
    await page.waitForFunction(() => {
      const state = document.querySelector("#state")?.textContent ?? "";
      return state !== "" && state !== "initial" && state !== "waiting";
    });
  }
}

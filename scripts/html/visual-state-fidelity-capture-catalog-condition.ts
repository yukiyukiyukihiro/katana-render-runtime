import path from "node:path";
import type { chromium } from "playwright";
import type { JsonValue } from "./dynamic-state";
import type { loadFeatureCatalog } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import {
  assertCatalogCaptureIdentity,
  type CatalogStage90ConditionPlan,
} from "./stage-score-suite";
import { catalogConditionIdentityFields } from "./visual-state-fidelity-catalog-condition-identity-fields";
import {
  type ChromeFontIdentityCapture,
  jsonRecord,
  type ResolvedCatalogChromeExecutable,
} from "./visual-state-fidelity-chrome-font-identity-request";
import {
  catalogFontIdentityCapture,
  requireResumeState,
  reusedCatalogCondition,
} from "./visual-state-fidelity-copy-catalog-stage90receipt";
import { executeCatalogCondition } from "./visual-state-fidelity-execute-catalog-condition";
import type { CatalogStage90ResumeState } from "./visual-state-fidelity-observation-manifest";
export async function collectCatalogConditions(
  browser: Awaited<ReturnType<typeof chromium.launch>>,
  catalog: ReturnType<typeof loadFeatureCatalog>,
  plan: CatalogStage90ConditionPlan,
  binary: string,
  binarySha256: string,
  outputDirectory: string,
  chromeExecutable: ResolvedCatalogChromeExecutable,
  prior: CatalogStage90ResumeState | undefined,
): Promise<{ conditions: JsonValue[]; fontIdentityCaptures: ChromeFontIdentityCapture[] }> {
  const conditions: JsonValue[] = [];
  const fontIdentityCaptures: ChromeFontIdentityCapture[] = [];
  for (const tuple of plan.conditions) {
    const reused = prior?.reusableConditionIds.has(tuple.conditionId) ?? false;
    const capture = reused
      ? reusedCatalogCondition(requireResumeState(prior), tuple.conditionId, outputDirectory)
      : await captureCatalogCondition(
          browser,
          catalog,
          tuple,
          binary,
          binarySha256,
          outputDirectory,
          chromeExecutable,
        );
    assertCatalogCaptureIdentity(
      tuple,
      jsonRecord(capture.condition, "catalog condition capture"),
      binarySha256,
    );
    conditions.push(capture.condition);
    fontIdentityCaptures.push(capture.fontIdentityRequest);
  }
  return { conditions, fontIdentityCaptures };
}
async function captureCatalogCondition(
  browser: Awaited<ReturnType<typeof chromium.launch>>,
  catalog: ReturnType<typeof loadFeatureCatalog>,
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  binary: string,
  binarySha256: string,
  outputDirectory: string,
  chromeExecutable: ResolvedCatalogChromeExecutable,
): Promise<{ condition: JsonValue; fontIdentityRequest: ChromeFontIdentityCapture }> {
  const entry = [...catalog.visualAspects, ...catalog.scriptCases].find(
    (candidate) => candidate.id === tuple.caseId,
  );
  if (!entry) throw new Error(`Missing catalog case: ${tuple.caseId}`);
  const fixtureSha = sha256File(tuple.fixturePath);
  if (fixtureSha !== tuple.sourceSha256)
    throw new Error(`Changed catalog fixture: ${tuple.conditionId}`);
  const label = tuple.conditionId.replace(/[^a-zA-Z0-9.-]+/g, "_");
  const chromePath = path.join(outputDirectory, `${label}-chrome.png`);
  const reportPath = path.join(outputDirectory, `${label}-krr.json`);
  const chromeReceiptPath = path.join(outputDirectory, `${label}-chrome-receipt.json`);
  try {
    const condition = await executeCatalogCondition(
      browser,
      entry,
      tuple,
      binary,
      binarySha256,
      fixtureSha,
      chromePath,
      reportPath,
      chromeReceiptPath,
      chromeExecutable,
    );
    const row = jsonRecord(condition, "catalog condition capture");
    return {
      condition,
      fontIdentityRequest: catalogFontIdentityCapture(row, tuple.conditionId),
    };
  } catch (error) {
    return {
      condition: {
        ...catalogConditionIdentityFields(tuple, fixtureSha, binarySha256),
        viewport: { ...tuple.viewport },
        status: "unverified",
        error: String(error),
        fontIdentityObservation: {
          status: "unknown",
          selectedFonts: [],
          unknownReasons: [String(error)],
        },
        resourceProvenance: { inventoryComplete: false, requests: [] },
      } as unknown as JsonValue,
      fontIdentityRequest: { conditionId: tuple.conditionId, selectedFonts: [], resourceFiles: [] },
    };
  }
}

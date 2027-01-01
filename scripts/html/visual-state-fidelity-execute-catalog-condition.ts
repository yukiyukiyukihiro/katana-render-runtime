import { randomUUID } from "node:crypto";
import path from "node:path";
import type { chromium } from "playwright";
import { withObserverBrowser } from "./chromium-font-capture";
import {
  type ChromeObserverFontFace,
  selectChromeObserverFontFaces,
} from "./chromium-observer-font-pins";
import { captureKrrCatalogCondition } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import type { CatalogStage90ConditionPlan } from "./stage-score-suite";
import { captureChromeCatalogCondition } from "./visual-state-fidelity-capture-chrome-catalog-condition";
import {
  unknownCatalogCondition,
  unverifiedChromeCatalogCondition,
  writeUnknownChromeReceipt,
} from "./visual-state-fidelity-catalog-condition-identity-fields";
import { catalogOperationSpec } from "./visual-state-fidelity-catalog-operation-spec";
import {
  jsonRecord,
  type ResolvedCatalogChromeExecutable,
} from "./visual-state-fidelity-chrome-font-identity-request";
export async function executeCatalogCondition(
  browser: Awaited<ReturnType<typeof chromium.launch>>,
  entry: CatalogCase,
  tuple: CatalogStage90ConditionPlan["conditions"][number],
  binary: string,
  binarySha256: string,
  fixtureSha: string,
  chromePath: string,
  reportPath: string,
  chromeReceiptPath: string,
  chromeExecutable: ResolvedCatalogChromeExecutable,
): Promise<JsonValue> {
  let traceBinding: JsonValue | undefined;
  let observerFaces: ChromeObserverFontFace[] = [];
  let chrome: Awaited<ReturnType<typeof captureChromeCatalogCondition>>;
  if (chromeExecutable.fontObserver) {
    const tracePath = `${chromePath}.trace.json`;
    const sessionId = randomUUID();
    const observed = await withObserverBrowser({
      executablePath: chromeExecutable.path,
      executableSha256: chromeExecutable.sha256,
      tracePath,
      sessionId,
      capture: (observedBrowser) =>
        captureChromeCatalogCondition(
          observedBrowser,
          entry,
          tuple.state,
          chromePath,
          tuple.viewport,
          tuple.conditionId,
          fixtureSha,
        ),
    });
    chrome = observed.value;
    observerFaces = selectChromeObserverFontFaces(
      chrome.fontIdentityObservation.selectedFonts,
      observed.trace.instances,
    );
    traceBinding = {
      schema: "krr-chromium-font-capture-v1",
      conditionId: tuple.conditionId,
      sourceSha256: fixtureSha,
      viewport: { ...tuple.viewport },
      browserExecutablePath: chromeExecutable.path,
      browserExecutableSha256: chromeExecutable.sha256,
      capturePath: path.resolve(chromePath),
      captureSha256: sha256File(chromePath),
      tracePath: path.resolve(tracePath),
      traceSha256: sha256File(tracePath),
      sessionId,
      argv: observed.argv,
      processId: observed.processId,
      actualExitCode: observed.actualExitCode,
    } as unknown as JsonValue;
  } else {
    chrome = await captureChromeCatalogCondition(
      browser,
      entry,
      tuple.state,
      chromePath,
      tuple.viewport,
      tuple.conditionId,
      fixtureSha,
    );
  }
  const spec = catalogOperationSpec(entry, tuple.state);
  if (spec.operationKind !== tuple.operationKind || spec.targetSelector !== tuple.targetSelector)
    throw new Error(`Catalog operation definition differs: ${tuple.conditionId}`);
  const krr = captureKrrCatalogCondition(binary, tuple.fixturePath, spec.expression, reportPath, {
    conditionId: tuple.conditionId,
    caseId: tuple.caseId,
    state: tuple.state,
    operationKind: tuple.operationKind,
    ...(tuple.targetSelector ? { targetSelector: tuple.targetSelector } : {}),
    viewport: { ...tuple.viewport },
  });
  writeUnknownChromeReceipt(
    chromeReceiptPath,
    tuple,
    fixtureSha,
    binarySha256,
    chrome,
    chromePath,
    chromeExecutable,
    chrome.resourceProvenance,
    traceBinding,
  );
  const condition =
    krr.status === "unknown"
      ? unknownCatalogCondition(
          tuple,
          fixtureSha,
          binarySha256,
          chrome,
          chromePath,
          reportPath,
          chromeReceiptPath,
          krr,
        )
      : unverifiedChromeCatalogCondition(
          tuple,
          fixtureSha,
          binarySha256,
          chrome,
          chromePath,
          reportPath,
          chromeReceiptPath,
          krr,
        );
  return observerFaces.length === 0
    ? condition
    : ({
        ...jsonRecord(condition, "catalog capture condition"),
        observerFaces,
      } as unknown as JsonValue);
}

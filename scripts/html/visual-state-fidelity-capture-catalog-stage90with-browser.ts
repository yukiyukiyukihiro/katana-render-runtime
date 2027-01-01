import fs from "node:fs";
import path from "node:path";
import {
  type CatalogCaptureProducerContext,
  captureCatalogProducerContext,
  catalogProducerContextChanges,
} from "./catalog-capture-producer-context";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogComplete, loadFeatureCatalog } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import {
  assertCatalogStage90ConditionPlan,
  type CatalogStage90ConditionPlan,
} from "./stage-score-suite";
import { collectCatalogConditions } from "./visual-state-fidelity-capture-catalog-condition";
import {
  readCatalogStage90Resume,
  writeCatalogStage90ResumeReports,
} from "./visual-state-fidelity-catalog-stage90resume";
import type {
  CatalogStage90ChromeExecutablePin,
  CatalogStage90ResumeOptions,
  ResolvedCatalogChromeExecutable,
} from "./visual-state-fidelity-chrome-font-identity-request";
import {
  assertLaunchedChromeIdentity,
  requireChromeRuntimeVersion,
} from "./visual-state-fidelity-observation-manifest";
import {
  type CatalogStage90Capture,
  resolveCatalogChromeExecutable,
  selectCatalogDiagnosticConditions,
} from "./visual-state-fidelity-run-input";
export async function captureCatalogStage90(
  binary: string,
  planPath: string,
  outputDirectory: string,
  resume: CatalogStage90ResumeOptions | undefined,
  chromeExecutable: CatalogStage90ChromeExecutablePin | undefined,
  diagnosticConditions: readonly string[] | undefined,
): Promise<CatalogStage90Capture> {
  const catalog = loadFeatureCatalog();
  assertCatalogComplete(catalog);
  const fullPlan = assertCatalogStage90ConditionPlan(
    JSON.parse(fs.readFileSync(path.resolve(planPath), "utf8")) as JsonValue,
  );
  const plan = diagnosticConditions
    ? selectCatalogDiagnosticConditions(fullPlan, diagnosticConditions)
    : fullPlan;
  const binarySha256 = sha256File(binary);
  const catalogSha256 = sha256File("tests/fixtures/html/feature-catalog.json");
  if (fs.existsSync(outputDirectory))
    throw new Error("Catalog stage90 capture output directory already exists");
  fs.mkdirSync(outputDirectory);
  const producerContext = captureCatalogProducerContext(outputDirectory, "before");
  const requestedChrome = chromeExecutable
    ? resolveCatalogChromeExecutable(chromeExecutable)
    : undefined;
  const captured = await captureCatalogStage90WithBrowser(
    catalog,
    plan,
    binary,
    planPath,
    outputDirectory,
    binarySha256,
    producerContext,
    resume,
    requestedChrome,
  );
  if (sha256File(binary) !== binarySha256)
    throw new Error("Catalog probe binary changed during capture");
  if (requestedChrome !== undefined && sha256File(requestedChrome.path) !== requestedChrome.sha256)
    throw new Error("requested Chrome executable changed during capture");
  if (sha256File("tests/fixtures/html/feature-catalog.json") !== catalogSha256)
    throw new Error("Feature catalog changed during capture");
  const producerContextAfter = captureCatalogProducerContext(outputDirectory, "after");
  assertCatalogProducerContextStable(producerContext, producerContextAfter);
  return { catalogSha256, binarySha256, producerContext, plan, ...captured, producerContextAfter };
}
async function captureCatalogStage90WithBrowser(
  catalog: ReturnType<typeof loadFeatureCatalog>,
  plan: CatalogStage90ConditionPlan,
  binary: string,
  planPath: string,
  outputDirectory: string,
  binarySha256: string,
  producerContext: CatalogCaptureProducerContext,
  resume: CatalogStage90ResumeOptions | undefined,
  requestedChrome: ResolvedCatalogChromeExecutable | undefined,
): Promise<
  Pick<CatalogStage90Capture, "conditions" | "fontIdentityCaptures" | "chromeRuntimeVersion">
> {
  const { chromium } = await import("playwright");
  const server = requestedChrome
    ? await chromium.launchServer({ executablePath: requestedChrome.path, headless: true })
    : await chromium.launchServer({ channel: "chrome", headless: true });
  let browser: Awaited<ReturnType<typeof chromium.launch>> | undefined;
  try {
    const chromeIdentity = assertLaunchedChromeIdentity(server, requestedChrome);
    const connected = await chromium.connect(server.wsEndpoint());
    browser = connected;
    const chromeRuntimeVersion = requireChromeRuntimeVersion(connected);
    const prior = resume
      ? readCatalogStage90Resume(resume, planPath, {
          binaryPath: path.resolve(binary),
          chromeExecutablePath: chromeIdentity.path,
          chromeExecutableSha256: chromeIdentity.sha256,
          fontObserver: chromeIdentity.fontObserver === true,
          producerContext,
          chromeRuntimeVersion,
        })
      : undefined;
    writeCatalogStage90ResumeReports(outputDirectory, plan, prior);
    const captured = await collectCatalogConditions(
      connected,
      catalog,
      plan,
      binary,
      binarySha256,
      outputDirectory,
      chromeIdentity,
      prior,
    );
    return { ...captured, chromeRuntimeVersion };
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      await server.close();
    }
  }
}
function assertCatalogProducerContextStable(
  before: CatalogCaptureProducerContext,
  after: CatalogCaptureProducerContext,
): void {
  const changes = catalogProducerContextChanges(before, after);
  if (changes.length > 0)
    throw new Error(
      `Catalog capture producer context changed during capture: ${changes.join(", ")}`,
    );
}

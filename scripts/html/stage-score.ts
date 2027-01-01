import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { assertCatalogComplete, type FeatureCatalog, loadFeatureCatalog } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import { collectAnonymousFidelityFailures } from "./stage-score-collect-anonymous-fidelity-failures";
import {
  canonicalSourceSha,
  readCanonicalManifest,
  resolveArtifact,
} from "./stage-score-extract-sidebar-targets";
import { STAGE90_THRESHOLD } from "./stage-score-html84condition-identity";
import { parseTrustedPerformance, sha } from "./stage-score-stage90manifest";
import type {
  TrustedImageExpectation,
  TrustedPerformance,
  TrustedStage90Expectations,
} from "./stage-score-strict-html84chrome-receipt";
import { record } from "./stage-score-strict-html84krr-receipt";
import type {
  AnonymousDocumentExpectations,
  CanonicalReport,
} from "./stage-score-strict-stage90manifest";

export {
  anonymousExpectationsAsTrusted,
  collectAnonymousFidelityFailures,
} from "./stage-score-collect-anonymous-fidelity-failures";
export { extractSidebarTargets } from "./stage-score-extract-sidebar-targets";
export {
  type Html84ConditionIdentity,
  STAGE90_THRESHOLD,
  type StageImageKind,
  type StageViewport,
} from "./stage-score-html84condition-identity";
export { loadAnonymousDocumentExpectations } from "./stage-score-load-anonymous-document-expectations";
export { assertStage90Manifest } from "./stage-score-performance";
export type { Stage90Manifest } from "./stage-score-stage90manifest";
export {
  assertStrictHtml84ChromeReceipt,
  type PerformancePhase,
  type StageImageResult,
  type TrustedImageExpectation,
  type TrustedPerformance,
  type TrustedStage90Expectations,
} from "./stage-score-strict-html84chrome-receipt";
export {
  assertOnlyStrictKeys,
  assertStrictHtml84KrrReceipt,
} from "./stage-score-strict-html84krr-receipt";
export {
  type AnonymousDocumentExpectations,
  type AnonymousFidelityFailure,
  assertStrictStage90Manifest,
} from "./stage-score-strict-stage90manifest";
export function assertAnonymousFidelityResults(
  resultsValue: JsonValue,
  expectations: AnonymousDocumentExpectations,
): void {
  const failures = collectAnonymousFidelityFailures(resultsValue, expectations);
  if (failures.length > 0)
    throw new Error(
      `anonymous fidelity rejected:\n${failures.map((failure) => failure.message).join("\n")}`,
    );
}
export function loadCanonicalTrustedExpectations(
  catalogPath: string,
  scrollManifestPaths: string[],
  tocManifestPaths: string[],
  binarySha256: string,
  performanceReportPath: string,
): TrustedStage90Expectations {
  const catalog = loadFeatureCatalog(catalogPath);
  assertCatalogComplete(catalog);
  if (scrollManifestPaths.length === 0) throw new Error("canonical scroll manifests are required");
  const scrollReports = scrollManifestPaths.map((file) => readCanonicalManifest(file));
  const tocReports = tocManifestPaths.map((file) => readCanonicalManifest(file));
  const sourceSha256 = canonicalSourceSha(scrollReports, tocReports);
  const images = [
    ...scrollReports.flatMap((report) => canonicalScrollImages(report, catalog)),
    ...tocReports.flatMap((report) => canonicalTocImages(report, catalog)),
  ];
  if (images.length === 0) throw new Error("canonical manifests contain no images");
  const performance = readCanonicalPerformance(performanceReportPath);
  return {
    profile: "stage90",
    threshold: STAGE90_THRESHOLD,
    sourceSha256,
    binarySha256: sha(binarySha256, "binary SHA"),
    images,
    tocKeys: images.filter((image) => image.kind === "toc").map((image) => image.key),
    performance,
  };
}
function canonicalCaseId(catalog: FeatureCatalog, htmlPath: string): string {
  const fixture = path.resolve(htmlPath);
  const entry = [...catalog.visualAspects, ...catalog.scriptCases].find(
    (item) => path.resolve("tests/fixtures/html", item.fixture) === fixture,
  );
  if (!entry) throw new Error(`canonical manifest fixture is absent from catalog: ${htmlPath}`);
  return entry.id;
}
function canonicalScrollImages(
  report: CanonicalReport,
  catalog: FeatureCatalog,
): TrustedImageExpectation[] {
  if (!report.scrolls || report.scrolls.length === 0)
    throw new Error("canonical scroll manifest has no scrolls");
  const caseId = canonicalCaseId(catalog, report.htmlPath);
  return report.scrolls.map((scroll) => ({
    key: `${caseId}/${report.viewport.width}x${report.viewport.height}@${report.viewport.scale}/initial/scroll/${scroll.name}`,
    caseId,
    viewport: report.viewport,
    state: "initial",
    kind: "scroll",
    actualScrollY: scroll.actual,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256: report.htmlSha256,
    referenceSha256: sha256File(resolveArtifact(scroll.capturePath)),
  }));
}
function canonicalTocImages(
  report: CanonicalReport,
  catalog: FeatureCatalog,
): TrustedImageExpectation[] {
  if (!report.entries || report.entries.length === 0)
    throw new Error("canonical TOC manifest has no entries");
  const caseId = canonicalCaseId(catalog, report.htmlPath);
  return report.entries.map((entry) => ({
    key: `${caseId}/${report.viewport.width}x${report.viewport.height}@${report.viewport.scale}/initial/toc/${entry.destination}`,
    caseId,
    viewport: report.viewport,
    state: "initial",
    kind: "toc",
    actualScrollY: entry.scrollY,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256: report.htmlSha256,
    referenceSha256: sha256File(resolveArtifact(entry.capturePath)),
  }));
}
function readCanonicalPerformance(file: string): TrustedPerformance {
  const value = JSON.parse(fs.readFileSync(path.resolve(file), "utf8")) as JsonValue;
  if (!record(value) || !record(value.performance))
    throw new Error("canonical performance report is missing performance");
  return parseTrustedPerformance(value.performance);
}

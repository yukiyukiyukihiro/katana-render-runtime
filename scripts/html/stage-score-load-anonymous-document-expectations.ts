import { sha256File } from "./reference-capture";
import { viewportKey } from "./stage-score-compare-image-contract";
import {
  assertCanonicalScrollPlan,
  canonicalSourceSha,
  extractSidebarTargets,
  readCanonicalManifest,
  resolveArtifact,
} from "./stage-score-extract-sidebar-targets";
import { sha } from "./stage-score-stage90manifest";
import type { TrustedImageExpectation } from "./stage-score-strict-html84chrome-receipt";
import type {
  AnonymousDocumentExpectations,
  CanonicalReport,
} from "./stage-score-strict-stage90manifest";
export async function loadAnonymousDocumentExpectations(
  scrollManifestPaths: string[],
  binarySha256: string,
): Promise<AnonymousDocumentExpectations> {
  const required = new Set(["1280x900@1", "960x720@1", "620x900@1"]);
  if (scrollManifestPaths.length !== required.size)
    throw new Error("anonymous document requires three viewport manifests");
  const reports = scrollManifestPaths.map(readCanonicalManifest);
  const seen = new Set(reports.map((report) => viewportKey(report.viewport)));
  if (seen.size !== required.size || [...required].some((key) => !seen.has(key)))
    throw new Error("anonymous document viewport set is incomplete");
  const sourceSha256 = canonicalSourceSha(reports, []);
  const tocTargets = await extractSidebarTargets(reports[0]?.htmlPath ?? "");
  const firstEntries = reports[0]?.entries ?? [];
  if (firstEntries.length !== tocTargets.size)
    throw new Error(
      `anonymous document TOC coverage is incomplete: ${firstEntries.length}/${tocTargets.size}`,
    );
  const tocKeys = new Set(firstEntries.map((entry) => `${entry.destination}:${entry.hash}`));
  if (tocKeys.size !== tocTargets.size || [...tocTargets].some((target) => !tocKeys.has(target)))
    throw new Error("anonymous document TOC entries differ from DOM");
  const viewports = reports.map((report) => {
    const entries = report.entries ?? [];
    if (
      entries.length !== tocTargets.size ||
      new Set(entries.map((entry) => `${entry.destination}:${entry.hash}`)).size !== tocTargets.size
    )
      throw new Error("anonymous document TOC coverage differs");
    if (entries.some((entry) => !tocKeys.has(`${entry.destination}:${entry.hash}`)))
      throw new Error("anonymous document TOC destination differs");
    if (!report.scrolls || report.scrolls.length === 0)
      throw new Error("anonymous document scroll coverage is empty");
    assertCanonicalScrollPlan(report);
    return {
      viewport: report.viewport,
      maxScrollY: report.maxScrollY,
      scrollKeys: report.scrolls.map((scroll) => scroll.name),
      tocKeys: entries.map((entry) => entry.destination),
    };
  });
  return {
    profile: "stage90-anonymous-document",
    sourceSha256,
    binarySha256: sha(binarySha256, "binary SHA"),
    images: reports.flatMap((report) => anonymousImages(report, sourceSha256)),
    viewports,
  };
}
function anonymousImages(report: CanonicalReport, sourceSha256: string): TrustedImageExpectation[] {
  const viewportName = viewportKey(report.viewport);
  const prefix = `anonymous-document/${viewportName}/initial`;
  const scrollImages = (report.scrolls ?? []).map((scroll) => ({
    key: `${prefix}/scroll/${scroll.name}`,
    caseId: "anonymous-document",
    viewport: report.viewport,
    state: "initial",
    kind: "scroll" as const,
    actualScrollY: scroll.actual,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256,
    referenceSha256: sha256File(resolveArtifact(scroll.capturePath)),
  }));
  const tocImages = (report.entries ?? []).map((entry) => ({
    key: `${prefix}/toc/${entry.destination}`,
    caseId: "anonymous-document",
    viewport: report.viewport,
    state: "initial",
    kind: "toc" as const,
    actualScrollY: entry.scrollY,
    maxScrollY: report.maxScrollY,
    viewportHeight: report.viewport.height,
    sourceSha256,
    referenceSha256: sha256File(resolveArtifact(entry.capturePath)),
  }));
  return [...scrollImages, ...tocImages];
}

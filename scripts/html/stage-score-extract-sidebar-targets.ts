import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { sha, text } from "./stage-score-stage90manifest";
import { finite, record } from "./stage-score-strict-html84krr-receipt";
import type { CanonicalReport } from "./stage-score-strict-stage90manifest";
export async function extractSidebarTargets(htmlPath: string): Promise<Set<string>> {
  const html = fs.readFileSync(path.resolve(htmlPath), "utf8");
  const targets = new Set<string>();
  await new HTMLRewriter()
    .on("nav.sidebar a.toc-item", {
      element(element) {
        const hash = element.getAttribute("href");
        if (hash?.startsWith("#") && hash.length > 1) targets.add(`${hash.slice(1)}:${hash}`);
      },
    })
    .transform(new Response(html))
    .text();
  if (targets.size === 0) throw new Error("anonymous document sidebar TOC is empty");
  return targets;
}
export function assertCanonicalScrollPlan(report: CanonicalReport): void {
  const positions = (report.scrolls ?? [])
    .map((scroll) => scroll.actual)
    .sort((left, right) => left - right);
  if (
    positions[0] !== 0 ||
    positions.at(-1) !== report.maxScrollY ||
    report.scrolls?.at(-1)?.name !== "bottom"
  )
    throw new Error("anonymous document scroll plan lacks top or bottom");
  const gapLimit = report.viewport.height * 0.8 + 0.01;
  for (let index = 1; index < positions.length; index += 1)
    if ((positions[index] ?? 0) - (positions[index - 1] ?? 0) > gapLimit)
      throw new Error("anonymous document scroll coverage gap");
}
export function readCanonicalManifest(file: string): CanonicalReport {
  const value = JSON.parse(fs.readFileSync(path.resolve(file), "utf8")) as JsonValue;
  if (
    !record(value) ||
    typeof value.htmlPath !== "string" ||
    typeof value.htmlSha256 !== "string" ||
    !record(value.viewport)
  )
    throw new Error(`invalid canonical manifest: ${file}`);
  const viewport = value.viewport;
  if (
    typeof viewport.width !== "number" ||
    typeof viewport.height !== "number" ||
    typeof viewport.scale !== "number"
  )
    throw new Error(`invalid canonical viewport: ${file}`);
  return {
    htmlPath: value.htmlPath,
    htmlSha256: sha(value.htmlSha256, "manifest source SHA"),
    viewport: { width: viewport.width, height: viewport.height, scale: viewport.scale },
    maxScrollY: finite(value.maxScrollY, "manifest maxScrollY"),
    ...(Array.isArray(value.scrolls) ? { scrolls: value.scrolls.map(parseCanonicalScroll) } : {}),
    ...(Array.isArray(value.entries) ? { entries: value.entries.map(parseCanonicalEntry) } : {}),
  };
}
function parseCanonicalScroll(value: JsonValue): {
  name: string;
  actual: number;
  capturePath: string;
} {
  if (!record(value)) throw new Error("invalid canonical scroll");
  return {
    name: text(value.name, "scroll name"),
    actual: finite(value.actual, "actual scroll"),
    capturePath: text(value.capturePath, "scroll capture"),
  };
}
function parseCanonicalEntry(value: JsonValue): {
  destination: string;
  hash: string;
  capturePath: string;
  targetVisible: boolean;
  scrollY: number;
} {
  if (!record(value) || value.targetVisible !== true)
    throw new Error("invalid canonical TOC entry");
  const destination = text(value.destination, "TOC destination");
  const hash = text(value.hash, "TOC hash");
  if (hash !== `#${destination}`) throw new Error("canonical TOC hash differs");
  return {
    destination,
    hash,
    capturePath: text(value.capturePath, "TOC capture"),
    targetVisible: true,
    scrollY: finite(value.scrollY, "TOC scroll"),
  };
}
export function canonicalSourceSha(
  reports: CanonicalReport[],
  tocReports: CanonicalReport[],
): string {
  const all = [...reports, ...tocReports];
  const source = all[0]?.htmlSha256;
  if (!source || all.some((report) => report.htmlSha256 !== source))
    throw new Error("canonical source SHA differs");
  if (all.some((report) => sha256File(report.htmlPath) !== source))
    throw new Error("canonical source file changed");
  return source;
}
export function resolveArtifact(file: string): string {
  const resolved = path.resolve(file);
  if (!fs.existsSync(resolved)) throw new Error(`canonical capture is missing: ${file}`);
  return resolved;
}

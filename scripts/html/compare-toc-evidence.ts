import fs from "node:fs";
import path from "node:path";
import { compareEntry, uniqueEntries, viewportValue } from "./compare-toc-evidence-entry";
import {
  type Options,
  options,
  REQUIRED_DESTINATIONS,
  read,
  text,
  validateManifest,
} from "./compare-toc-evidence-manifest";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import { type ScoreReport, sha256File } from "./reference-capture";

function main(): void {
  const config = options(Bun.argv);
  if (!fs.existsSync(config.binaryPath) || fs.lstatSync(config.binaryPath).isSymbolicLink())
    throw new Error(`missing or symlinked binary: ${config.binaryPath}`);
  if (sha256File(config.binaryPath) !== config.binarySha256) throw new Error("binary SHA mismatch");
  const manifest = validateManifest(config);
  const reports = [1280, 960, 620].map((width) => compareViewport(width, config));
  const rows = reports.flatMap((report) => report.rows);
  const failures = reports.flatMap((report) => report.failures);
  const sourceSha256s = [...new Set(rows.map((row) => row.sourceSha256))];
  if (sourceSha256s.length !== 1) throw new Error("source SHA differs across viewports");
  const report = {
    kind: "known-red-regression",
    acceptance: false,
    performanceVerified: false,
    krrBinarySha256: config.binarySha256,
    actualBinarySha256: sha256File(config.binaryPath),
    manifestPath: config.manifestPath,
    manifestSha256: sha256File(config.manifestPath),
    binaryPath: config.binaryPath,
    binaryShaVerified: true,
    sourceSha256s,
    sourceShaVerified: true,
    tocInventoryComplete: rows.length === 48,
    manifestBound: manifest.caseCount === 3,
    count: rows.length,
    failures,
    results: rows,
  };
  fs.writeFileSync(config.output, `${JSON.stringify(report, null, 2)}\n`);
  console.log(
    JSON.stringify({ count: rows.length, failures: failures.length, output: config.output }),
  );
}
function compareViewport(
  width: number,
  config: Options,
): { rows: ReturnType<typeof compareEntry>[]; failures: string[] } {
  const krr = read(path.join(config.krrRoot, `${config.krrPrefix}-${width}`, "toc-report.json"));
  const chrome = read(
    path.join(config.chromeRoot, `${config.chromePrefix}-${width}`, "scroll-coverage.json"),
  );
  const { viewport, krrEntries, chromeEntries } = validateViewport(width, krr, chrome);
  const rows: ReturnType<typeof compareEntry>[] = [];
  const failures: string[] = [];
  const scores = new Map<string, ScoreReport>();
  for (const entry of krrEntries.values()) {
    const destination = text(entry.destination);
    const reference = chromeEntries.get(destination);
    if (!reference) throw new Error(`missing Chrome entry: ${width}/${destination}`);
    const row = compareEntry(width, viewport, krr, entry, reference, destination, scores);
    rows.push(row);
    failures.push(...entryFailures(row, destination));
  }
  return { rows, failures };
}
function validateViewport(
  width: number,
  krr: { [key: string]: JsonValue },
  chrome: { [key: string]: JsonValue },
): {
  viewport: { width: number; height: number; scale: number };
  krrEntries: Map<string, { [key: string]: JsonValue }>;
  chromeEntries: Map<string, { [key: string]: JsonValue }>;
} {
  if (krr.htmlSha256 !== chrome.htmlSha256) throw new Error(`source fixture mismatch: ${width}`);
  const viewport = viewportValue(krr.viewport);
  const chromeViewport = viewportValue(chrome.viewport);
  if (viewport.width !== chromeViewport.width || viewport.height !== chromeViewport.height)
    throw new Error(`viewport mismatch: ${width}`);
  if (
    !Number.isFinite(viewport.scale) ||
    viewport.scale <= 0 ||
    viewport.scale !== chromeViewport.scale
  )
    throw new Error(`viewport scale mismatch: ${width}`);
  const krrEntries = uniqueEntries(jsonRecords(krr.entries, "KRR entries"), width, "KRR");
  const chromeEntries = uniqueEntries(
    jsonRecords(chrome.toc, "Chrome TOC entries"),
    width,
    "Chrome",
  );
  if (krrEntries.size !== chromeEntries.size || krrEntries.size !== 16)
    throw new Error(`TOC inventory mismatch: ${width}`);
  if (!sameDestinations(krrEntries, chromeEntries))
    throw new Error(`TOC destinations mismatch: ${width}`);
  const sourcePath = strictFile(chrome.htmlPath, "source HTML");
  if (
    sha256File(sourcePath) !== text(chrome.htmlSha256) ||
    sha256File(sourcePath) !== text(krr.htmlSha256)
  )
    throw new Error(`source HTML SHA mismatch: ${width}`);
  return { viewport, krrEntries, chromeEntries };
}
function entryFailures(row: ReturnType<typeof compareEntry>, destination: string): string[] {
  const failures: string[] = [];
  if (!row.scrollExact) failures.push(`${row.viewport}/${destination}:scroll`);
  if (!row.targetTopVerified) failures.push(`${row.viewport}/${destination}:targetTop`);
  if (!row.targetVisible) failures.push(`${row.viewport}/${destination}:visibility`);
  if (!row.pointerValid) failures.push(`${row.viewport}/${destination}:pointer`);
  if (row.score.rmseScore < 90 || row.score.maeScore < 90)
    failures.push(`${row.viewport}/${destination}:score90`);
  return failures;
}
function sameDestinations(
  krrEntries: Map<string, { [key: string]: JsonValue }>,
  chromeEntries: Map<string, { [key: string]: JsonValue }>,
): boolean {
  if (krrEntries.size !== REQUIRED_DESTINATIONS.size) return false;
  for (const destination of REQUIRED_DESTINATIONS) {
    if (!krrEntries.has(destination) || !chromeEntries.has(destination)) return false;
  }
  return true;
}
function strictFile(value: JsonValue | undefined, kind: string): string {
  const result = path.resolve(text(value));
  if (!fs.existsSync(result) || fs.lstatSync(result).isSymbolicLink())
    throw new Error(`missing or symlinked ${kind}: ${result}`);
  if (!fs.statSync(result).isFile()) throw new Error(`${kind} is not a file: ${result}`);
  return result;
}
if (import.meta.main) main();

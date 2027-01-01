import fs from "node:fs";
import path from "node:path";
import { type JsonValue, jsonRecords } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export interface Options {
  krrRoot: string;
  chromeRoot: string;
  binarySha256: string;
  binaryPath: string;
  manifestPath: string;
  output: string;
  krrPrefix: string;
  chromePrefix: string;
}
export function options(argv: string[]): Options {
  const value = (name: string): string => {
    const index = argv.indexOf(name);
    const result = argv.at(index + 1);
    if (index < 0 || result === undefined || result.startsWith("--"))
      throw new Error(`missing ${name}`);
    return result;
  };
  return {
    krrRoot: path.resolve(value("--krr-root")),
    chromeRoot: path.resolve(value("--chrome-root")),
    binarySha256: value("--binary-sha256"),
    binaryPath: path.resolve(value("--binary-path")),
    manifestPath: path.resolve(value("--manifest")),
    output: path.resolve(value("--output")),
    krrPrefix: argv.includes("--krr-prefix") ? value("--krr-prefix") : "current-toc",
    chromePrefix: argv.includes("--chrome-prefix") ? value("--chrome-prefix") : "full-png-current",
  };
}
export function read(file: string): { [key: string]: JsonValue } {
  const value = JSON.parse(fs.readFileSync(file, "utf8")) as JsonValue;
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`invalid report: ${file}`);
  return value as { [key: string]: JsonValue };
}
export const REQUIRED_DESTINATIONS = new Set([
  "ch1",
  "s11",
  "s12",
  "s13",
  "s14",
  "s15",
  "ch2",
  "s21",
  "s22",
  "s23",
  "s24",
  "s25",
  "s26",
  "s27",
  "s28",
  "changelog",
]);
export function validateManifest(config: Options): { caseCount: number } {
  const manifest = read(config.manifestPath);
  if (manifest.kind !== "toc_pointer_diagnostic") throw new Error("invalid TOC manifest kind");
  if (text(manifest.source_html_sha256) !== text(readReportSource(config, 1280).htmlSha256))
    throw new Error("TOC manifest source SHA mismatch");
  const runtime = record(manifest.runtime_binary, "runtime binary");
  if (
    text(runtime.sha256) !== config.binarySha256 ||
    path.resolve(text(runtime.path)) !== config.binaryPath
  )
    throw new Error("TOC manifest binary mismatch");
  if (sha256File(path.resolve(text(runtime.path))) !== text(runtime.sha256))
    throw new Error("TOC manifest binary SHA mismatch");
  const cases = jsonRecords(manifest.cases, "TOC manifest cases");
  if (cases.length !== 3) throw new Error("TOC manifest viewport inventory mismatch");
  const requiredReports = new Set(
    [1280, 960, 620].map((width) =>
      path.join(config.krrRoot, `${config.krrPrefix}-${width}`, "toc-report.json"),
    ),
  );
  for (const entry of cases) {
    const reportPath = path.resolve(text(entry.report));
    if (!requiredReports.delete(reportPath))
      throw new Error(`unexpected or duplicate TOC report: ${reportPath}`);
    if (sha256File(reportPath) !== text(entry.report_sha256))
      throw new Error(`TOC report SHA mismatch: ${reportPath}`);
    if (entry.entries !== 16) throw new Error("TOC manifest entry count mismatch");
  }
  return { caseCount: cases.length };
}
function readReportSource(config: Options, width: number): { [key: string]: JsonValue } {
  return read(
    path.join(config.chromeRoot, `${config.chromePrefix}-${width}`, "scroll-coverage.json"),
  );
}
function record(value: JsonValue | undefined, name: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`invalid ${name}`);
  return value;
}
export function targetVisibility(
  declared: JsonValue | undefined,
  targetTop: JsonValue | undefined,
  targetHeight: JsonValue | undefined,
  viewportHeight: number,
): boolean {
  if (
    declared !== true ||
    typeof targetTop !== "number" ||
    !Number.isFinite(targetTop) ||
    typeof targetHeight !== "number" ||
    !Number.isFinite(targetHeight) ||
    targetHeight <= 0
  )
    return false;
  return targetTop < viewportHeight && targetTop + targetHeight > 0;
}
export function text(value: JsonValue | undefined): string {
  if (typeof value !== "string" || value.length === 0) throw new Error("invalid text");
  return value;
}
export function finiteNumber(value: JsonValue | undefined): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error("invalid number");
  return value;
}
export function file(value: JsonValue | undefined): string {
  const result = path.resolve(text(value));
  if (!fs.existsSync(result) || fs.lstatSync(result).isSymbolicLink())
    throw new Error(`missing or symlinked PNG: ${result}`);
  return result;
}

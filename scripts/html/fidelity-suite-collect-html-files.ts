import fs from "node:fs";
import path from "node:path";
import {
  parseInputOptions,
  parseThresholdOptions,
  parseTocBuildReport,
  type SuiteOptions,
  type SuiteScope,
  type SuiteViewport,
  suiteArgumentValues,
  VIEWPORTS,
} from "./fidelity-suite-options";
import {
  isRequirementsAssemblyFile,
  requirementsFile,
  requirementsInput,
} from "./requirements-document";
export function parseSuiteOptions(argv: string[]): SuiteOptions {
  const values = suiteArgumentValues(argv);
  const binary = values.get("--binary");
  if (!binary) throw new Error("Missing required option: --binary");
  const { input, inputs } = parseInputOptions(values);
  const { phase, minScore } = parseThresholdOptions(values);
  return {
    phase,
    ...parseTocBuildReport(values),
    binary: path.resolve(binary),
    input: input ? path.resolve(input) : null,
    inputs,
    output: path.resolve(values.get("--output") ?? "tmp/html-chrome-fidelity-suite"),
    minScore,
    ...parseViewportOption(values),
  };
}
function parseViewportOption(values: Map<string, string>): Pick<SuiteOptions, "viewport"> {
  if (!values.has("--viewport")) return {};
  const value = values.get("--viewport");
  if (!value) throw new Error("--viewport requires WIDTHxHEIGHT");
  return { viewport: parseViewport(value) };
}
export function scopedOutputFilename(scope: SuiteScope, filename: string): string {
  return scope === "partial" ? `partial-${filename}` : filename;
}
function parseViewport(value: string): SuiteViewport {
  const match = value.match(/^(\d+)x(\d+)$/);
  const width = match?.[1] ? Number(match[1]) : NaN;
  const height = match?.[2] ? Number(match[2]) : NaN;
  const viewport = VIEWPORTS.find(
    (candidate) => candidate.width === width && candidate.height === height,
  );
  if (!viewport) {
    const supported = VIEWPORTS.map(
      ({ width: candidateWidth, height: candidateHeight }) =>
        `${candidateWidth}x${candidateHeight}`,
    ).join(", ");
    throw new Error(`--viewport must match a supported viewport: ${supported}`);
  }
  return viewport;
}
export function scrollPositionsMatch(expected: number, actual: number): boolean {
  return Math.abs(actual - expected) < 0.01;
}
export function inputFiles(options: SuiteOptions): string[] {
  if (options.input)
    return [path.resolve(options.input) === requirementsInput ? requirementsFile() : options.input];
  if (!fs.statSync(options.inputs).isDirectory())
    throw new Error(`HTML input directory is missing: ${options.inputs}`);
  return collectHtmlFiles(options.inputs);
}
export function collectHtmlFiles(directory: string): string[] {
  // 復元先の一時パスではなく、分割前の文書パスで採点順を決める。
  return discoverInputs(directory)
    .sort()
    .map((file) => (file === requirementsInput ? requirementsFile() : file));
}
function discoverInputs(directory: string): string[] {
  const canonical = fs.realpathSync(directory);
  const files = fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    if (entry.name.startsWith(".")) return [];
    const entryPath = path.join(directory, entry.name);
    if (entry.isDirectory()) return discoverInputs(entryPath);
    if (!entry.isFile() || !entry.name.endsWith(".html")) return [];
    const file = path.join(canonical, entry.name);
    if (file === requirementsInput) throw new Error("Duplicate requirements fixture");
    return isRequirementsAssemblyFile(file) ? [] : [entryPath];
  });
  if (canonical === path.dirname(requirementsInput)) files.push(requirementsInput);
  return files;
}

import path from "node:path";
import { type FidelityPhase, fidelityThresholdForPhase } from "./fidelity-phase";
import type { ScoreReport } from "./reference-capture";
export const VIEWPORTS = [
  { width: 1280, height: 900 },
  { width: 960, height: 720 },
  { width: 620, height: 900 },
] as const;
export type SuiteViewport = (typeof VIEWPORTS)[number];
export type SuiteScope = "full" | "partial";
const BOTTOM_SCROLL_REQUEST = 1_000_000_000;
export const SCROLLS = [
  { name: "0", requested: 0 },
  { name: "600", requested: 600 },
  { name: "1800", requested: 1800 },
  { name: "bottom", requested: BOTTOM_SCROLL_REQUEST },
] as const;
export interface SuiteOptions {
  tocBuildReport?: string;
  binary: string;
  input: string | null;
  inputs: string;
  output: string;
  minScore: number;
  phase?: FidelityPhase;
  viewport?: SuiteViewport;
}
export interface CaseResult {
  fixture: string;
  width: number;
  height: number;
  requestedScrollY: number;
  krrScrollY: number;
  chromeScrollY: number;
  score: ScoreReport;
  passed: boolean;
  outputDir: string;
  error?: string;
}
export interface ProbeResult {
  scrolls: Map<string, number>;
  htmlSha256: string;
}
export function scrollLabel(scroll: number): string {
  return scroll === BOTTOM_SCROLL_REQUEST ? "bottom" : String(scroll);
}
export function suiteArgumentValues(argv: string[]): Map<string, string> {
  const values = new Map<string, string>();
  const allowed = new Set([
    "--binary",
    "--input",
    "--inputs",
    "--output",
    "--min-score",
    "--toc-build-report",
    "--phase",
    "--viewport",
  ]);
  for (let index = 0; index < argv.length; index += 2) {
    const name = argv.at(index);
    const value = argv.at(index + 1);
    if (!name || !allowed.has(name) || value === undefined || value.startsWith("--")) {
      throw new Error(`Invalid suite argument near index ${index}`);
    }
    values.set(name, value);
  }
  return values;
}
export function parseInputOptions(values: Map<string, string>): {
  input: string | null;
  inputs: string;
} {
  const input = values.get("--input") ?? null;
  if (input && values.has("--inputs")) throw new Error("Use only one of --input and --inputs");
  return {
    input,
    inputs: path.resolve(values.get("--inputs") ?? "tests/fixtures/html"),
  };
}
export function parseThresholdOptions(values: Map<string, string>): {
  phase: FidelityPhase;
  minScore: number;
} {
  const phase = (values.get("--phase") ?? "final") as FidelityPhase;
  const defaultScore = phase === "interim" ? "90" : phase === "release95" ? "95" : "99";
  const minScore = Number(values.get("--min-score") ?? defaultScore);
  if (!Number.isFinite(minScore) || minScore < 0 || minScore > 100) {
    throw new Error("--min-score must be between 0 and 100");
  }
  fidelityThresholdForPhase(phase, minScore);
  return { phase, minScore };
}
export function parseTocBuildReport(
  values: Map<string, string>,
): Pick<SuiteOptions, "tocBuildReport"> {
  const report = values.get("--toc-build-report");
  return report ? { tocBuildReport: path.resolve(report) } : {};
}

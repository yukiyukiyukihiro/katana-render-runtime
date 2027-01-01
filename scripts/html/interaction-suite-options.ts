import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
export type InteractionName = "link" | "scroll" | "form" | "js";
export interface InteractionState {
  link: { url: string };
  scroll: { scrollY: number; contentHeight: number; viewportHeight: number };
  form: { value: string; result: string };
  js: { expanded: boolean | null; result: string };
}
export interface InteractionReport {
  inputSha256: string;
  browser: {
    name: string;
    version: string;
    viewport: { width: number; height: number };
    scale: number;
  };
  states: Partial<InteractionState>;
  performance?: { firstFrameMs: number; closeMs: number; contractMaxMs: number };
}
export interface InteractionSuiteOptions {
  htmlPath: string;
  outputDir: string;
  width: number;
  height: number;
  scale: number;
  krrReport?: string;
  maxPerformanceMs: number;
}
export interface InteractionSuiteResult {
  evidenceKind: "supplemental-interaction-regression";
  matchedInteractions: number;
  totalInteractions: number;
  passed: boolean;
  comparisons: Record<InteractionName, { passed: boolean; mismatches: string[] }>;
  performance: InteractionReport["performance"] | null;
  performancePassed: boolean | null;
}
export const INTERACTIONS: InteractionName[] = ["link", "scroll", "form", "js"];
export function parseInteractionOptions(argv: string[]): InteractionSuiteOptions {
  const allowed = new Set([
    "--html",
    "--output",
    "--width",
    "--height",
    "--scale",
    "--krr-report",
    "--max-performance-ms",
  ]);
  const values = new Map<string, string>();
  for (let index = 0; index < argv.length; index += 2) {
    const name = argv.at(index);
    const value = argv.at(index + 1);
    if (!name || !allowed.has(name) || value === undefined || value.startsWith("--")) {
      throw new Error(`Invalid interaction argument near index ${index}`);
    }
    values.set(name, value);
  }
  const html = values.get("--html");
  if (!html) throw new Error("Missing required option: --html");
  const integer = (name: string, fallback: number): number => {
    const value = Number(values.get(name) ?? fallback);
    if (!Number.isInteger(value) || value < 1) throw new Error(`Invalid integer option: ${name}`);
    return value;
  };
  const scale = Number(values.get("--scale") ?? "1");
  const budget = Number(values.get("--max-performance-ms") ?? "60000");
  if (!Number.isFinite(scale) || scale <= 0 || !Number.isFinite(budget) || budget <= 0) {
    throw new Error("Invalid numeric interaction option");
  }
  const options: InteractionSuiteOptions = {
    htmlPath: path.resolve(html),
    outputDir: path.resolve(values.get("--output") ?? "tmp/html-interaction-suite"),
    width: integer("--width", 1280),
    height: integer("--height", 900),
    scale,
    maxPerformanceMs: budget,
  };
  const krrReport = values.get("--krr-report");
  if (krrReport !== undefined) options.krrReport = path.resolve(krrReport);
  return options;
}
export function sha256(filePath: string): string {
  return createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

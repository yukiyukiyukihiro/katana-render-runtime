import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
export type CaptureMode = "viewport" | "full-page" | "scroll";
export type ImageFailurePolicy = "complete" | "natural-width";
export interface CaptureOptions {
  htmlPath: string;
  krrPath: string;
  outputDir: string;
  width: number;
  height: number;
  scale: number;
  mode: CaptureMode;
  scrollY: number;
  minScore: number;
  expectedHtmlSha256?: string;
}
export interface ImageSize {
  width: number;
  height: number;
}
export interface ScoreReport {
  score: number;
  rmseScore: number;
  maeScore: number;
  minScore: number;
  passed: boolean;
  dimensions: ImageSize;
}
export interface BrowserMetadata {
  name: string;
  version: string;
  actualScrollY: number;
}
export function parseOptions(argv: string[]): CaptureOptions {
  const knownOptions = new Set([
    "--html",
    "--krr",
    "--output",
    "--width",
    "--height",
    "--scale",
    "--mode",
    "--scroll-y",
    "--min-score",
  ]);
  for (let index = 0; index < argv.length; index += 1) {
    const argument = argv.at(index);
    if (argument === undefined || !knownOptions.has(argument)) {
      throw new Error(`Invalid CLI argument at index ${index}: ${argument}`);
    }
    const value = argv.at(index + 1);
    if (value === undefined || value.startsWith("--")) {
      throw new Error(`Missing value for CLI argument: ${argument}`);
    }
    index += 1;
  }
  const get = (name: string, fallback?: string): string => {
    const index = argv.indexOf(name);
    const value = index >= 0 ? argv.at(index + 1) : undefined;
    if (value !== undefined) return value;
    if (fallback !== undefined) return fallback;
    throw new Error(`Missing required option: ${name}`);
  };
  const number = (name: string, fallback: number, minimum = 0, integer = false): number => {
    const value = Number(get(name, String(fallback)));
    if (!Number.isFinite(value) || value < minimum || (integer && !Number.isInteger(value)))
      throw new Error(`Invalid number option: ${name}`);
    return value;
  };
  const mode = get("--mode", "viewport");
  if (mode !== "viewport" && mode !== "full-page" && mode !== "scroll") {
    throw new Error(`Invalid capture mode: ${mode}`);
  }
  const minScore = number("--min-score", 99, 0);
  if (minScore > 100) throw new Error("Invalid number option: --min-score");
  return {
    htmlPath: path.resolve(get("--html")),
    krrPath: path.resolve(get("--krr")),
    outputDir: path.resolve(get("--output", "tmp/html-chrome-fidelity")),
    width: number("--width", 1280, 1, true),
    height: number("--height", 720, 1, true),
    scale: number("--scale", 1, 0.1),
    mode,
    scrollY: number("--scroll-y", 0, 0, true),
    minScore,
  };
}
export function parseMetricOutput(value: string): number {
  const match = value.match(/\(([-+]?\d*\.?\d+(?:e[-+]?\d+)?)\)/i);
  if (!match?.[1]) throw new Error(`ImageMagick metric parse failed: ${value.trim()}`);
  const parsed = Number(match[1]);
  if (!Number.isFinite(parsed)) throw new Error(`Invalid image metric: ${value.trim()}`);
  return parsed;
}
export function scoreFromErrors(
  rmseError: number,
  maeError: number,
  minScore: number,
): ScoreReport {
  const rmseScore = Math.max(0, 100 * (1 - rmseError));
  const maeScore = Math.max(0, 100 * (1 - maeError));
  const score = Math.min(rmseScore, maeScore);
  return {
    score,
    rmseScore,
    maeScore,
    minScore,
    passed: score >= minScore,
    dimensions: { width: 0, height: 0 },
  };
}
export function sha256File(filePath: string): string {
  return createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}
export function assertInputUnchanged(before: string, after: string): void {
  if (before !== after) throw new Error("HTML input changed while capture was running");
}
export function assertExpectedInputSha(expected: string | undefined, actual: string): void {
  if (expected !== undefined && expected !== actual) {
    throw new Error(`HTML input SHA changed: expected ${expected}, got ${actual}`);
  }
}

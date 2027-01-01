import fs from "node:fs";
import path from "node:path";
import type { CliParsedOptions } from "./reference_compare_options";
export interface ReferencePair {
  slug: string;
  officialPath: string;
  katanaPath: string;
  officialSvgPath: string;
  katanaSvgPath: string;
}
export interface MermaidFixtureInventory {
  contract: "explicit-fixture-directory-and-glob" | "observed-official-png-subset";
  expected: string[];
  scored: string[];
  skippedEmpty: Array<{ slug: string; reason: string }>;
}
export function assertExactPairInventory(directory: string, expected: string[], role: string) {
  const actual = fs
    .readdirSync(directory)
    .filter((fileName) => fileName.endsWith(".pair.json"))
    .map((fileName) => fileName.slice(0, -".pair.json".length))
    .sort();
  const sortedExpected = [...expected].sort();
  if (JSON.stringify(actual) !== JSON.stringify(sortedExpected)) {
    throw new Error(
      `Strict ${role} pair inventory mismatch; expected=${sortedExpected.join(",")}; actual=${actual.join(",")}`,
    );
  }
}
export function buildPair(ctxOptions: CliParsedOptions, fileName: string): ReferencePair {
  const slug = path.basename(fileName, ".png");
  return {
    slug,
    officialPath: path.join(ctxOptions.officialDir, fileName),
    katanaPath: path.join(ctxOptions.katanaDir, fileName),
    officialSvgPath: path.join(ctxOptions.officialDir, `${slug}.svg`),
    katanaSvgPath: path.join(ctxOptions.katanaSvgDir ?? ctxOptions.katanaDir, `${slug}.svg`),
  };
}

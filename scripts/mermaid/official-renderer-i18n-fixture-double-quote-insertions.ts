import { expect } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { runInNewContext } from "node:vm";
import { MermaidRuntimeScripts } from "./official-renderer-i18n";
export const runtimeScriptNames = MermaidRuntimeScripts.paths().map((it) => path.basename(it));
export function expectLoadedBefore(dependency: string, consumer: string) {
  expect(runtimeScriptNames).toContain(dependency);
  expect(runtimeScriptNames).toContain(consumer);
  expect(runtimeScriptNames.indexOf(dependency)).toBeLessThan(runtimeScriptNames.indexOf(consumer));
}
export function expectSourcePreserved(source: string) {
  const scripts = MermaidRuntimeScripts.paths()
    .filter((name) => /source_i18n_(context|normalize)\.js$/.test(name))
    .map((name) => fs.readFileSync(name, "utf8"))
    .join("\n");
  expect(
    runInNewContext(`${scripts}\nkatanaNormalizeMermaidSourceI18n(source)`, { source }),
  ).toEqual({
    source,
    replacements: [],
  });
}
export function expectOnlyDoubleQuoteInsertions(negative: string, positive: string) {
  const negativeCharacters = Array.from(negative);
  const positiveCharacters = Array.from(positive);
  let negativeIndex = 0;
  for (const character of positiveCharacters) {
    if (negativeCharacters[negativeIndex] === character) {
      negativeIndex += 1;
    } else {
      expect(character).toBe('"');
    }
  }
  expect(negativeIndex).toBe(negativeCharacters.length);
}

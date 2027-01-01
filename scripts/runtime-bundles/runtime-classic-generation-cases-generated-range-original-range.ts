import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { type RawSourceMap, SourceMapConsumer, SourceMapGenerator } from "source-map-js";
import { parseRuntimeBundleMode, parseRuntimeBundleOptions } from "./runtime-bundle-cli";
import { classicEvalLiteral, parsedClassicGenerationMap } from "./runtime-classic-generation";
import {
  classicBundleNames,
  completeEvidenceRows,
  invalidCliArguments,
  requireCompleteClassicBundles,
  sparseSource,
} from "./runtime-classic-generation-fixture-callee-annotation";
import { classicGenerationInputPath, classicPhysicalMap } from "./runtime-rollup-bundler";
export function registerGeneratedRangeOriginalRange(): void {
  test("runtime bundle CLI keeps legacy mode parsing and accepts evidence only with check", () => {
    expect(parseRuntimeBundleMode(["--check"])).toBe("check");
    expect(parseRuntimeBundleMode(["--write"])).toBe("write");
    expect(() => parseRuntimeBundleMode(["--check", "--write"])).toThrow();
    expect(parseRuntimeBundleOptions(["--check"])).toEqual({
      mode: "check",
      classicGenerationEvidence: false,
    });
    expect(parseRuntimeBundleOptions(["--check", "--classic-generation-evidence"])).toEqual({
      mode: "check",
      classicGenerationEvidence: true,
    });
  });
  for (const [argv, label] of invalidCliArguments)
    test(`runtime bundle CLI rejects ${label}`, () => {
      expect(() => parseRuntimeBundleOptions(argv)).toThrow();
    });
  for (const missingName of classicBundleNames)
    test(`actual completed evidence rejects missing ${missingName} classic bundle`, () => {
      const rows = completeEvidenceRows.filter((bundle) => bundle.definition.name !== missingName);
      expect(() => requireCompleteClassicBundles(rows)).toThrow(
        "actual completed evidence must include all three classic bundles",
      );
    });
  test.each([
    "if(/^\\u00a0+$/.test(text))return",
    "const value='\\u{1F600}'; /*😀é*/",
    "\ufeffvar value=1;\r\nvar other=2;",
    "var text='\\\\unicode';",
  ])("same SWC physical literal and Acorn decode retain exact bytes: %s", (expected) => {
    const call = `/*😀é*/ globalThis.eval(${JSON.stringify(expected)});`;
    expect(Buffer.from(classicEvalLiteral(call))).toEqual(Buffer.from(expected));
    expect(classicEvalLiteral(`import x from 'unused'; ${call}`, true)).toBe(expected);
  });
  test.each([
    "void 0;",
    "globalThis.eval('a');globalThis.eval('a');",
    "globalThis['eval']('a');",
    "const call=globalThis.eval;call('a');",
    "let globalThis;globalThis.eval('a');",
    "globalThis=null;globalThis.eval('a');",
    "globalThis.eval=null;globalThis.eval('a');",
    "globalThis.eval('a'+'b');",
    "globalThis.eval(...['a']);",
    "globalThis.eval('a','b');",
    "function f(globalThis){return globalThis;}globalThis.eval('a');",
  ])("canonical eval structure rejects changed source: %s", (code) => {
    expect(() => classicEvalLiteral(code)).toThrow();
  });
  test("physical map shifts actual sparse anchors and leaves header/trim/tail unmapped", async () => {
    const source = sparseSource("var emoji='😀é';\r\nvar end=1;\r\n ");
    const header = "// generated\n// name\n";
    const physical = await classicPhysicalMap(source, header, "unit.js");
    const map = JSON.parse(physical) as RawSourceMap;
    const consumer = new SourceMapConsumer(map);
    const generated: Array<{ line: number; column: number }> = [];
    consumer.eachMapping((item) =>
      generated.push({ line: item.generatedLine, column: item.generatedColumn }),
    );
    expect(generated).toEqual([
      { line: 4, column: 0 },
      { line: 5, column: 0 },
    ]);
    expect(consumer.originalPositionFor({ line: 1, column: 0 }).source).toBeNull();
    expect(consumer.originalPositionFor({ line: 6, column: 0 }).source).toBeNull();
  });
  test.each(["generated range", "original range", "sourceRoot", "missing source content"])(
    "map validation rejects %s",
    (kind) => {
      const source = sparseSource("a\nb");
      const map = JSON.parse(source.map) as {
        sources: string[];
        sourcesContent: string[];
        sourceRoot?: string;
        mappings: string;
      };
      if (kind === "sourceRoot") map.sourceRoot = "/changed";
      if (kind === "missing source content") map.sourcesContent = [];
      if (kind === "generated range" || kind === "original range") {
        const generator = new SourceMapGenerator();
        generator.setSourceContent("physical.js", source.code);
        generator.addMapping({
          generated: { line: kind === "generated range" ? 5 : 1, column: 0 },
          original: { line: kind === "original range" ? 8 : 1, column: 0 },
          source: "physical.js",
        });
        map.mappings = JSON.parse(generator.toString()).mappings as string;
      }
      expect(() => parsedClassicGenerationMap({ ...source, map: JSON.stringify(map) })).toThrow();
    },
  );
  test.each(["regular", "absolute", "traversal", "outside", "symlink", "parent symlink"])(
    "generation physical input guard handles %s before bytes read",
    verifyPhysicalInput,
  );
}

async function verifyPhysicalInput(kind: string) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "classic-path-")));
  try {
    fs.writeFileSync(path.join(root, "input.js"), "unit");
    let name = "input.js";
    if (kind === "absolute") name = path.join(root, name);
    if (kind === "traversal") name = "../input.js";
    if (kind === "outside") name = "/outside/never-read.js";
    if (kind === "symlink" || kind === "parent symlink") {
      fs.symlinkSync(kind === "symlink" ? path.join(root, name) : root, path.join(root, "link"));
      name = kind === "symlink" ? "link" : "link/input.js";
    }
    const result = classicGenerationInputPath(root, name);
    if (kind === "regular") await expect(result).resolves.toBe(path.join(root, name));
    else await expect(result).rejects.toThrow(/canonical|root/);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

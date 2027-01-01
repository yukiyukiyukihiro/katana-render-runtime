import { afterAll, expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import { getLineInfo } from "acorn";
import { DrawioRuntimeBundleDefinition } from "#drawio/runtime_definition";
import { MermaidRuntimeBundleDefinition } from "#mermaid/runtime_definition";
import { RuntimeBundleDefinition } from "#shared/runtime_bundle";
import {
  definitions,
  fixture,
  fixtureDirectory,
  libraryMap,
  loader,
  transformCases,
} from "./runtime-fragment-loader-fixture-library-map";
import { RuntimeScriptNormalizer } from "./runtime-script-normalizer";
export function registerNonAsciiRetainedRaw(): void {
  test.each([
    ["Mermaid", MermaidRuntimeBundleDefinition.create()],
    ["Drawio", DrawioRuntimeBundleDefinition.create()],
  ] as const)("%s preserves the production compiler input", (_label, definition) => {
    const previousAssembly = [
      ...definition.fragments.map((fragment) => loader.load(fragment)),
      definition.entrypoint.trim(),
      "",
    ].join("\n");
    const previousInput = new RuntimeScriptNormalizer().deduplicateFunctionDeclarations(
      previousAssembly,
    );
    expect(loader.loadDefinition(definition)).toBe(previousInput);
  });
  test("shared assembly rejects a module entry rather than inspecting an empty program", () => {
    const definition = new RuntimeBundleDefinition("mathjax", "mathjax.js", [], "", "module.ts");
    expect(() => loader.loadDefinition(definition)).toThrow(
      "Runtime definition uses a module entry",
    );
  });
  test("shared assembly retains the last declaration and the real entrypoint", () => {
    const definition = new RuntimeBundleDefinition(
      "mermaid",
      "mermaid.js",
      [],
      " function shared() { return 1; }\nfunction shared() { return 2; }\nshared(); ",
    );
    const program = loader.loadDefinition(definition);
    expect(program).not.toContain("return 1");
    expect(program).toContain("function shared() { return 2; }");
    expect(program.endsWith("shared();\n")).toBe(true);
  });
  afterAll(() => fs.rmSync(fixtureDirectory, { recursive: true, force: true }));
  test.each(definitions.filter((definition) => definition.bundledEntryPath === null))(
    "%s provenance preserves canonical classic input bytes",
    (definition) => {
      const result = loader.loadDefinitionWithProvenance(definition);
      expect(result.code).toBe(loader.loadDefinition(definition));
      expect(result.rawInputs.map((input) => input.sourcePath)).toEqual(
        definition.fragments.map((fragment) => fragment.sourcePath),
      );
      expect(result.entrypoint.rawSourcePath).toBeNull();
      expect(result.entrypoint.sourceSha256).toBe(
        createHash("sha256").update(definition.entrypoint.trim()).digest("hex"),
      );
    },
  );
  test("provenance retains canonical module rejection before empty assembly", () => {
    const definition = definitions.find((item) => item.name === "mathjax");
    if (!definition) throw new Error("canonical MathJax definition missing");
    expect(() => loader.loadDefinitionWithProvenance(definition)).toThrow(
      "Runtime definition uses a module entry",
    );
  });
  test.each(transformCases)("%s records only the first exact removal", (transform, target) => {
    const raw = `${target}\nconst retained = 1;\n${target}`;
    const { result, definition, sourceLoader } = fixture(raw, transform);
    expect(result.code).toBe(sourceLoader.loadDefinition(definition));
    expect(result.code.split(target)).toHaveLength(2);
    expect(result.rawInputs[0]?.transformRemovals).toEqual([
      {
        start: 0,
        end: target.length,
        startPosition: { line: 1, column: 0 },
        endPosition: { line: 1, column: target.length },
      },
    ]);
    expect(result.rawInputs[0]?.sourceSha256).toBe(createHash("sha256").update(raw).digest("hex"));
  });
  test.each(transformCases)("%s preserves missing-target failure", (transform) => {
    expect(() => fixture("const retained = 1;", transform)).toThrow(
      "Runtime bundle transform target was not found",
    );
  });
  test("non-ASCII retained raw span maps through both standard library layers", () => {
    const raw =
      "function shared(){return 1;}\n/* 日本😀 */ const retained = 2;\nfunction shared(){return 3;}";
    const { result, sourcePath, definition, sourceLoader } = fixture(
      raw,
      "verbatim",
      " shared(); ",
    );
    expect(result.code).toBe(sourceLoader.loadDefinition(definition));
    expect(result.code).not.toContain("return 1");
    const generated = getLineInfo(result.code, result.code.indexOf("retained"));
    const intermediate = libraryMap(result.normalizationMap).originalPositionFor(generated);
    const original = libraryMap(result.assemblyMap).originalPositionFor(intermediate);
    const expected = getLineInfo(raw, raw.indexOf("retained"));
    expect({ source: original.source, line: original.line, column: original.column }).toEqual({
      source: sourcePath,
      ...expected,
    });
    expect(original.name).toBeNull();
    expect(result.duplicateRemovals).toHaveLength(1);
    expect(result.rawInputs[0]?.rawLength).toBe(raw.length);
  });
  test("generated labels and virtual entrypoint are not assigned raw origin", () => {
    const { result } = fixture("const retained = 1;", "verbatim", " retained; ");
    const assembly = libraryMap(result.assemblyMap);
    const label = result.generatedSpans.find((span) => span.kind === "label");
    if (!label) throw new Error("generated label provenance missing");
    expect(assembly.originalPositionFor(label.startPosition).source).toBeNull();
    expect(
      assembly.originalPositionFor(result.entrypoint.assembledRange.startPosition).source,
    ).toBe(result.entrypoint.source);
    expect(result.entrypoint.kind).toBe("entrypoint");
    expect(result.entrypoint.rawSourcePath).toBeNull();
  });
  test("removed function newline retains separate exclusion evidence despite map anchor", () => {
    const { result } = fixture("function shared(){return 1;}\nfunction shared(){return 2;}");
    const removed = result.duplicateRemovals[0];
    const label = result.generatedSpans.find((span) => span.kind === "label");
    if (!removed || !label) throw new Error("duplicate/label evidence missing");
    const generated = getLineInfo(result.code, label.end);
    const anchor = libraryMap(result.normalizationMap).originalPositionFor(generated);
    expect({ line: anchor.line, column: anchor.column }).toEqual(removed.startPosition);
    expect(removed.end).toBeGreaterThan(removed.start);
    expect(result.code).not.toContain("return 1");
  });
  test("empty classic input keeps the original final newline and no raw attribution", () => {
    const definition = new RuntimeBundleDefinition("mermaid", "test.js", [], "   ");
    const result = loader.loadDefinitionWithProvenance(definition);
    expect(result.code).toBe(loader.loadDefinition(definition));
    expect(result.code).toBe("\n");
    expect(result.rawInputs).toEqual([]);
    expect(result.duplicateRemovals).toEqual([]);
    expect(result.entrypoint.assembledRange.start).toBe(result.entrypoint.assembledRange.end);
  });
}

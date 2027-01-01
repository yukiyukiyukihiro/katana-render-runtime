import { expect, test } from "bun:test";
import { runtimeAssetFreshnessEntries } from "./runtime-asset-common";
export function registerFreshnessAstFails(): void {
  test("runtime asset freshness AST ignores interface and nested source kind lookalikes", () => {
    const source = [
      'interface RuntimeAssetDefinition { source?: { kind: "patched-upstream"; upstreamVersion: string }; }',
      'const helper = { kind: "patched-upstream", upstreamVersion: "fake-helper" };',
      'function nested() { const DEFINITIONS = [{ kind: "nested-fake", version: "0", latestUrl: "fake" }]; }',
      "const DEFINITIONS = [",
      '  { kind: "catalog-item", version: "artifact-2.0", latestUrl: "https://example.test/latest",',
      '    source: { kind: "patched-upstream", upstreamVersion: "upstream-1.0" } },',
      "];",
    ].join("\n");

    expect(runtimeAssetFreshnessEntries(source)).toEqual([
      { kind: "catalog-item", version: "upstream-1.0", latestUrl: "https://example.test/latest" },
    ]);
  });
  test("runtime asset freshness AST fails closed for malformed or ambiguous catalog shapes", () => {
    const asset = (fields: string) => `{ kind: "sample", ${fields} }`;
    const catalog = (elements: string, prefix = "") =>
      `${prefix}\nconst DEFINITIONS = [${elements}];`;
    const valid = asset('version: "1.0", latestUrl: "https://example.test/latest"');
    const invalidSources = [
      ["empty table", catalog("")],
      ["missing required version", catalog(asset('latestUrl: "https://example.test/latest"'))],
      [
        "empty required version",
        catalog(asset('version: "", latestUrl: "https://example.test/latest"')),
      ],
      [
        "nonliteral version",
        catalog(asset('version: VERSION, latestUrl: "https://example.test/latest"')),
      ],
      ["spread asset", catalog(`...${valid}`)],
      [
        "spread field",
        catalog(asset('version: "1.0", latestUrl: "https://example.test/latest", ...extra')),
      ],
      [
        "duplicate key",
        catalog(asset('version: "1.0", version: "2.0", latestUrl: "https://example.test/latest"')),
      ],
      ["duplicate kind", catalog(`${valid}, ${valid}`)],
      [
        "patched upstream is nonliteral",
        catalog(
          asset(
            'version: "1.0", latestUrl: "https://example.test/latest", source: { kind: "patched-upstream", upstreamVersion: upstream }',
          ),
        ),
      ],
      [
        "patched source spread",
        catalog(
          asset(
            'version: "1.0", latestUrl: "https://example.test/latest", source: { ...base, kind: "patched-upstream", upstreamVersion: "1.0" }',
          ),
        ),
      ],
      ["DEFINITIONS missing", "const OTHER = [];"],
      ["nested-only DEFINITIONS", "function nested() { const DEFINITIONS = []; }"],
      ["DEFINITIONS ambiguous", catalog(valid, `const DEFINITIONS = [${valid}];`)],
      ["invalid syntax", 'const DEFINITIONS = [{ kind: "sample", version: "1", latestUrl: ];'],
    ] as const;

    for (const [label, source] of invalidSources) {
      expect(() => runtimeAssetFreshnessEntries(source), label).toThrow();
    }
  });
}

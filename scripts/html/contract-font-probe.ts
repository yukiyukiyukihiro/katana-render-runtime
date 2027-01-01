import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { sourceCode } from "./harness-contract-graph";

export const probePath = "scripts/html/visual-state-fidelity-catalog-stage90observation.ts";

export const productionImporter = "scripts/html/visual-state-fidelity.ts";

export const importerPaths = [
  productionImporter,
  "scripts/html/visual-state-fidelity-font-identity-response.ts",
  "scripts/html/visual-state-fidelity-preflight-font-identity-condition.ts",
];

export const probeSource = fs.readFileSync(
  path.join(import.meta.dir, "visual-state-fidelity-catalog-stage90observation.ts"),
  "utf8",
);

export const importerSources = new Map<string, string>(
  importerPaths.map((name): [string, string] => [
    name,
    fs.readFileSync(path.join(import.meta.dir, path.basename(name)), "utf8"),
  ]),
);

export const read = (name: string) =>
  importerSources.get(name) ?? (name === probePath ? probeSource : undefined);

export const probeContext = (importer?: string, importerSource?: string) => ({
  name: probePath,
  ...(importer === undefined ? {} : { importer }),
  ...(importerSource === undefined ? {} : { importerSource }),
  read,
});
export function contractFontProbe(): void {
  test("accepts only the actual synchronous probe in its production caller context", () => {
    const importerSource = importerSources.get(importerPaths[0] ?? "");
    expect(importerSource).toContain('from "./visual-state-fidelity-catalog-stage90observation"');
    expect(importerSource).toContain("runChromeFontIdentityProbe(");
    for (const importer of importerPaths) {
      const importerSourceForRoute = importerSources.get(importer);
      if (importerSourceForRoute === undefined)
        throw new Error(`Expected importer source is missing: ${importer}`);
      expect(sourceCode(probeSource, probeContext(importer, importerSourceForRoute))).not.toContain(
        "!unresolved-executable",
      );
    }
  });

  test("keeps the reviewed probe route stable when source prefixes move its AST positions", () => {
    const importer = importerPaths[0];
    if (importer === undefined) throw new Error("Production importer path is missing");
    const importerSource = importerSources.get(importer);
    if (importerSource === undefined) throw new Error("Production importer source is missing");
    expect(
      sourceCode(
        `// position-independent-probe-fixture\n${probeSource}`,
        probeContext(importer, importerSource),
      ),
    ).not.toContain("!unresolved-executable");
  });

  test("resolves the moved probe importer without changing the pinned probe", () => {
    const importer = productionImporter;
    const importerSource = importerSources.get(importer);
    if (importerSource === undefined) throw new Error("Probe importer source is missing");
    expect(importerSource).toContain('from "./visual-state-fidelity-catalog-stage90observation"');
    expect(sourceCode(probeSource, probeContext(importer, importerSource))).not.toContain(
      "!unresolved-executable",
    );
  });

  test.each([
    ["missing caller context", undefined, undefined],
    ["wrong importer", "scripts/html/other.ts", "scripts/html/fidelity-acceptance-cli.ts"],
  ])("keeps the probe unresolved with %s", (_label, importer, contextSource) => {
    const importerSource = contextSource ? importerSources.get(contextSource) : undefined;
    expect(sourceCode(probeSource, probeContext(importer, importerSource))).toContain(
      "!unresolved-executable",
    );
  });

  test.each([
    ["argv change", '"--nocapture",', '"--test-threads=1",'],
    ["binary change", "spawnSync(absoluteBinary, args, {", "spawnSync(untrustedBinary, args, {"],
    [
      "environment key change",
      "KRR_CHROME_FONT_IDENTITY_OUTPUT: absoluteResponse",
      "KRR_CHROME_FONT_IDENTITY_OUTPUT: untrustedResponse",
    ],
    [
      "second process call",
      "  if (result.error)\n",
      '  spawnSync(absoluteBinary, args, { encoding: "buffer" });\n  if (result.error)\n',
    ],
  ])("rejects a changed reviewed probe: %s", (_label, before, after) => {
    expect(probeSource).toContain(before);
    const changed = probeSource.replace(before, after);
    const productionImporterSource = importerSources.get(productionImporter);
    if (productionImporterSource === undefined)
      throw new Error("Production importer source is missing");
    expect(changed).not.toBe(probeSource);
    expect(
      sourceCode(changed, {
        name: probePath,
        importer: productionImporter,
        importerSource: productionImporterSource,
        read,
      }),
    ).toContain("!unresolved-executable");
  });
}

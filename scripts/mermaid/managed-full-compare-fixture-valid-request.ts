import type { validGeometryEvidence } from "./managed-full-compare-fixture-valid-geometry-evidence";
import { validateLanguageScoreEvidence } from "./managed-full-compare-results";
export function validateNativeGeometryEvidence(
  expected: string[],
  evidence: ReturnType<typeof validGeometryEvidence>,
  overrides: {
    scores?: unknown;
    context?: unknown;
    geometry?: unknown;
    pins?: ReadonlyMap<string, string>;
    knownFailures?: Array<{
      slug: string;
      reason: "paint-projected-raster-dimensions-differ";
      official: { width: number; height: number };
      actual: { width: number; height: number };
    }>;
  } = {},
): ReturnType<typeof validateLanguageScoreEvidence> {
  return validateLanguageScoreEvidence(
    "en",
    expected,
    overrides.scores ?? evidence.scores,
    evidence.inventory,
    overrides.context ?? evidence.context,
    overrides.geometry ?? evidence.geometry,
    { role: "native-product", pngSha256BySlug: overrides.pins ?? nativePngPins(expected) },
    overrides.knownFailures ?? [],
  );
}
export function slugs(count: number): string[] {
  const values = Array.from(
    { length: count },
    (_, index) => `fixture-${String(index + 1).padStart(2, "0")}`,
  );
  values[0] = "20-02-sankey-beta";
  return values;
}
export function nativePngPins(expected: string[]): Map<string, string> {
  return new Map(expected.map((slug) => [slug, "f".repeat(64)]));
}
export function validRequest() {
  const pin = (name: string) => ({ path: `/repo/${name}`, sha256: "a".repeat(64) });
  const language = (code: string) => ({
    fixtures: `/repo/fixtures/${code}`,
    officialTemplate: pin(`official-${code}.json`),
    officialReceipt: pin(`official-${code}-receipt.json`),
    officialProcessEvidence: pin(`official-${code}-process.json`),
    officialPairDirectory: `/repo/pairs/${code}`,
  });
  return {
    schema: "krr-mermaid-managed-full-run-request-v1",
    repositoryRoot: "/repo",
    outputRoot: "/repo/tmp/managed-run",
    sourceManifest: pin("source.json"),
    protectedRegistry: pin("protected.json"),
    binary: "/repo/target/debug/krr",
    runtime: pin("mermaid.js"),
    tools: {
      cargo: pin("cargo"),
      rustc: pin("rustc"),
      python: pin("python"),
      bun: pin("bun"),
      mermaidJs: pin("mermaid-vendor.js"),
      mermaidZenUmlJs: pin("zenuml-vendor.js"),
    },
    languages: { en: language("en"), ja: language("ja") },
  };
}

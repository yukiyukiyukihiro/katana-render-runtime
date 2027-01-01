import type { JsonValue, verifyMermaidPair } from "./mermaid-pair-manifest";
import type { VerifiedNativeRenderBinding } from "./native-render-provenance";
export function validateNativePairBinding(
  ctxNativeBindings: Map<string, VerifiedNativeRenderBinding>,
  slug: string,
  candidate: ReturnType<typeof verifyMermaidPair>,
) {
  const nativeBinding = ctxNativeBindings.get(slug);
  if (nativeBinding === undefined) {
    throw new Error(`Strict native render binding is missing ${slug}`);
  }
  const nativeExpected = {
    nativeRenderBindingsSha256: nativeBinding.receiptSha256,
    nativeRenderBinarySha256: nativeBinding.receipt.binarySha256After,
    nativeSourceParserSha256: nativeBinding.receipt.sourceParserSha256After,
    nativeInputMarkdownSha256: nativeBinding.row.inputMarkdownSha256,
    nativeOutputSvgSha256: nativeBinding.row.outputSvgSha256,
  };
  for (const [key, value] of Object.entries(nativeExpected)) {
    if (configValue(candidate.config, key) !== value) {
      throw new Error(`Strict native render pair binding mismatch for ${slug}: ${key}`);
    }
  }
}
export function validateOfficialSourceProvenance(
  slug: string,
  fenceSource: string,
  canonicalSource: string,
  expected: {
    originalFenceSourceSha256: string;
    canonicalSourceSha256: string;
    originalFenceLanguage: string | undefined;
    sourceAdapterPolicy: string;
    sourceMarkdownSha256: string;
    referenceScope: "formal" | "diagnostic";
  },
  official: ReturnType<typeof verifyMermaidPair>,
) {
  validateStrictOfficialSourceProvenance({
    slug,
    document: official.provenance.document,
    sourceSvgSha256: official.sourceSvgSha256,
    fenceSource,
    canonicalSource,
    expected,
  });
}
export function validateStrictOfficialSourceProvenance(input: {
  slug: string;
  document: JsonValue;
  sourceSvgSha256: string;
  fenceSource: string;
  canonicalSource: string;
  expected: {
    originalFenceSourceSha256: string;
    canonicalSourceSha256: string;
    originalFenceLanguage: string | undefined;
    sourceAdapterPolicy: string;
    sourceMarkdownSha256: string;
    referenceScope: "formal" | "diagnostic";
  };
}) {
  const document = recordValue(input.document, "document");
  const fixture = recordValue(document.fixture ?? null, "fixture");
  const sources = recordValue(document.sources ?? null, "sources");
  const rendererAssets = recordValue(document.rendererAssets ?? null, "renderer assets");
  const raw = recordValue(
    recordValue(document.stages ?? null, "stages").rawMermaid ?? null,
    "raw stage",
  );
  const restored = recordValue(
    recordValue(document.stages ?? null, "stages").restored ?? null,
    "restored stage",
  );
  const normalized = recordValue(
    recordValue(document.stages ?? null, "stages").normalized ?? null,
    "normalized stage",
  );
  const runtimeScripts = rendererAssets.runtimeScripts;
  const rawSha = stringValue(raw.sha256, "raw stage hash");
  if (
    document.schema !== "katana-mermaid-render-provenance-v1" ||
    document.diagnosticOnly !== true ||
    document.accepted !== false ||
    document.referenceMode !== "strictVendorOriginal" ||
    document.referenceScope !== input.expected.referenceScope ||
    document.primaryStage !== "rawMermaid" ||
    document.primarySvgSha256 !== rawSha ||
    rawSha !== input.sourceSvgSha256 ||
    restored.sha256 !== rawSha ||
    normalized.sha256 !== rawSha ||
    !Array.isArray(runtimeScripts) ||
    runtimeScripts.length !== 0
  ) {
    throw new Error(`Official strict stage provenance is inconsistent for ${input.slug}`);
  }
  if (
    fixture.capturedFenceSource !== input.fenceSource ||
    fixture.capturedFenceSourceSha256 !== input.expected.originalFenceSourceSha256 ||
    fixture.originalSource !== input.canonicalSource ||
    fixture.canonicalSource !== input.canonicalSource ||
    fixture.canonicalSourceSha256 !== input.expected.canonicalSourceSha256 ||
    fixture.sourceAdapterPolicy !== input.expected.sourceAdapterPolicy ||
    fixture.fenceLanguage !== (input.expected.originalFenceLanguage ?? null) ||
    fixture.markdownSha256 !== input.expected.sourceMarkdownSha256 ||
    sources.preprocessed !== input.canonicalSource ||
    sources.preprocessedSha256 !== input.expected.canonicalSourceSha256 ||
    sources.renderInput !== input.canonicalSource ||
    sources.renderInputSha256 !== input.expected.canonicalSourceSha256
  ) {
    throw new Error(`Official strict source provenance does not match fixture ${input.slug}`);
  }
}
export function configValue(config: JsonValue, key: string): JsonValue | undefined {
  if (typeof config !== "object" || config === null || Array.isArray(config)) return undefined;
  return config[key];
}
export function recordValue(value: JsonValue, label: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`Invalid strict provenance ${label}`);
  }
  return value;
}
export function stringValue(value: JsonValue | undefined, label: string): string {
  if (typeof value !== "string") throw new Error(`Invalid strict provenance ${label}`);
  return value;
}

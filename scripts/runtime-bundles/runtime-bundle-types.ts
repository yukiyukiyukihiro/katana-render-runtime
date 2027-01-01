import { z } from "zod";
import type { RuntimeBundleDefinition } from "#shared/runtime_bundle";

export type RuntimeBundleMode = "write" | "check";

export interface ClassicGenerationSource {
  readonly code: string;
  readonly sha256: string;
}
export interface ClassicGenerationMappedSource extends ClassicGenerationSource {
  readonly map: string;
}
export interface ClassicRollupGeneration {
  readonly name: string;
  readonly normalizedProvenance: string;
  readonly normalized: ClassicGenerationSource;
  readonly inner: ClassicGenerationMappedSource;
  readonly wrapper: ClassicGenerationSource;
  readonly rollup: ClassicGenerationMappedSource;
  readonly final: ClassicGenerationMappedSource;
}
export interface ClassicGenerationEvidence {
  readonly generation: ClassicRollupGeneration;
  readonly header: string;
  readonly contentSha256: string;
  readonly physicalMap: string;
  readonly inputPins?: string | undefined;
}
export type ClassicGenerationObserver = (generation: ClassicRollupGeneration) => void;

export interface GeneratedBundle {
  readonly definition: RuntimeBundleDefinition;
  readonly outputPath: string;
  readonly content: string;
  readonly checksum: string;
  readonly classicGeneration?: ClassicGenerationEvidence;
}

const sourceSchema = z
  .object({ code: z.string(), sha256: z.string().regex(/^[a-f0-9]{64}$/) })
  .strict();
const mappedSchema = sourceSchema.extend({ map: z.string() }).strict();
export const classicRollupGenerationSchema = z
  .object({
    name: z.enum(["mermaid", "drawio", "zenuml"]),
    normalizedProvenance: z.string(),
    normalized: sourceSchema,
    inner: mappedSchema,
    wrapper: sourceSchema,
    rollup: mappedSchema,
    final: mappedSchema,
  })
  .strict();
export const classicGenerationEvidenceSchema = z
  .object({
    generation: classicRollupGenerationSchema,
    header: z.string(),
    contentSha256: z.string(),
    physicalMap: z.string(),
    inputPins: z.string().optional(),
  })
  .strict();

export const classicCompletedGenerationEvidenceSchema = classicGenerationEvidenceSchema
  .extend({ inputPins: z.string().min(1) })
  .strict();

export const CLASSIC_GENERATION_CONTROL_INPUTS = [
  "package.json",
  "bun.lock",
  "tsconfig.json",
  "biome.json",
  ...[
    "bundle-runtime",
    "runtime-bundle-cli",
    "runtime-rollup-bundler",
    "runtime-rollup-bundler-build",
    "runtime-rollup-bundler-chunk-inspection",
    "runtime-rollup-bundler-entry-module",
    "runtime-rollup-bundler-minify-bundle-source",
    "runtime-rollup-bundler-runtime-rollup-bundler-private-readonly",
    "runtime-bundle-command",
    "runtime-bundle-types",
    "runtime-classic-generation",
    "runtime-fragment-loader",
    "runtime-entry-names",
    "runtime-bundle-checks",
    "runtime-bundle-checksum",
    "runtime-bundle-definitions",
    "runtime-unused-origin",
    "runtime-unused-origin-browser-program",
    "runtime-unused-origin-browser-retained-program",
    "runtime-unused-origin-browser",
    "runtime-unused-origin-callback-type-removals",
    "runtime-unused-origin-compiler-expression",
    "runtime-unused-origin-diagnostic-schema",
    "runtime-unused-origin-inspect-node-programs",
    "runtime-unused-origin-inspect-sequence-vm-owner",
    "runtime-unused-origin-inspect-shared-svg-capture",
    "runtime-unused-origin-node-ast",
    "runtime-unused-origin-page-receiver",
    "runtime-unused-origin-physical-source",
    "runtime-unused-origin-resolve-span",
    "runtime-unused-origin-shared-svg-caller",
    "runtime-unused-origin-shared-svg-program-schema",
    "runtime-unused-origin-shared-svg-selected-nodes",
    "runtime-unused-origin-shared-svg",
    "runtime-unused-source-map",
    "runtime-script-normalizer",
    "runtime-bundle-paths",
  ].map((name) => `scripts/runtime-bundles/${name}.ts`),
  "scripts/runtime-bundles/runtime-css-variables.js",
  "scripts/mermaid/native-build-receipt.ts",
  "scripts/mermaid/native-build-receipt-artifact-envelope.ts",
  "scripts/mermaid/native-build-receipt-capacity-protection.ts",
  "scripts/mermaid/native-build-receipt-capacity-report.ts",
  "scripts/mermaid/native-build-receipt-cargo-metadata.ts",
  "scripts/mermaid/native-build-receipt-compiler-artifact.ts",
  "scripts/mermaid/native-build-receipt-current-binary-identity.ts",
  "scripts/mermaid/native-build-receipt-current-git-source.ts",
  "scripts/mermaid/native-build-receipt-observation-snapshots.ts",
  "scripts/mermaid/native-build-receipt-observer-bindings.ts",
  "scripts/mermaid/native-build-receipt-observer-fields.ts",
  "scripts/mermaid/native-build-receipt-observer-request-fields.ts",
  "scripts/mermaid/native-build-receipt-producer-environment.ts",
  "scripts/mermaid/native-build-receipt-snapshot-bindings.ts",
  "scripts/mermaid/native-build-receipt-summary.ts",
  "scripts/mermaid/native-build-receipt-verification.ts",
  ...[
    "native-cli-managed-build",
    "native-cli-managed-build-execution",
    "native-cli-managed-build-just-resolution-queries",
    "native-cli-managed-build-request",
    "native-cli-managed-build-schema",
    "native-cli-managed-build-schema-lifecycle",
    "native-cli-managed-input-schema",
    "native-cli-managed-inputs",
    "native-cli-managed-inputs-control-manifest",
    "native-cli-managed-inputs-verification",
    "native-cli-managed-process",
    "native-cli-managed-process-environment",
    "native-cli-managed-process-owned",
    "native-cli-managed-cargo",
    "native-cli-managed-cargo-capacity-preflight",
    "native-cli-managed-cargo-capacity",
    "native-cli-managed-cargo-preflight-observation",
    "native-cli-managed-cargo-verification",
    "native-cli-managed-json",
    "native-cli-managed-raw-fd",
  ].map((name) => `scripts/mermaid/${name}.ts`),
  "scripts/mermaid/native-cli-managed-control-inputs.json",
  "crates/katana-render-runtime/src/markdown/diagram_runtime/source/shared/runtime_bundle.ts",
  ...["mermaid", "drawio", "zenuml", "mathjax"].map(
    (name) =>
      `crates/katana-render-runtime/src/markdown/diagram_runtime/source/${name}/runtime_definition.ts`,
  ),
  ...[
    "rollup",
    "terser",
    "css-tree",
    "magic-string",
    "@swc/core",
    "@rollup/plugin-swc",
    "@rollup/plugin-commonjs",
    "@rollup/plugin-node-resolve",
    "acorn",
    "source-map-js",
    "zod",
    "acorn-loose",
    "acorn-walk",
  ].map((name) => `node_modules/${name}/package.json`),
] as const;

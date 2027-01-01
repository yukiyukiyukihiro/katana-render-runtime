import { createHash } from "node:crypto";
import { parseSync } from "@swc/core";
import { z } from "zod";
import { astObject, astSpan } from "./runtime-unused-origin";
export const base = "crates/katana-render-runtime/src/markdown/diagram_runtime/source";
export const entrypointOwnerPaths = [
  `${base}/mermaid/runtime_entrypoint.ts`,
  `${base}/mermaid/runtime_definition.ts`,
  `${base}/shared/runtime_bundle.ts`,
  "scripts/runtime-bundles/runtime-bundle-definitions.ts",
  "package.json",
] as const;
const hash = z.string().regex(/^[a-f0-9]{64}$/u);
const span = z
  .object({ start: z.number().int().nonnegative(), end: z.number().int().positive() })
  .strict();
export const entrypointOwnerSchema = z
  .object({
    kind: z.literal("owned-mermaid-template"),
    definition: z.literal("mermaid"),
    outputFile: z.literal("mermaid-runtime.min.js"),
    generatedSource: z.literal("@runtime/entrypoint/mermaid"),
    rawSourcePath: z.null(),
    exportSymbol: z.literal("MERMAID_RUNTIME_ENTRYPOINT"),
    pins: z.array(z.object({ sourcePath: z.string(), sourceSha256: hash }).strict()).length(5),
    exportSpan: span,
    registrySpan: span,
    literalSpan: span,
    constructorSpan: span,
    argumentSpan: span,
    cookedSha256: hash,
    generatedValueSha256: hash,
  })
  .strict();
export type EntrypointOwner = z.infer<typeof entrypointOwnerSchema>;
export const generatedEntrypointReadSchema = z
  .object({
    kind: z.literal("generated-entrypoint"),
    rawSourcePath: z.null(),
    generatedStart: span.shape.start,
    generatedEnd: span.shape.end,
    entryValueStart: span.shape.start,
    entryValueEnd: span.shape.end,
    generatedValueSha256: hash,
    owner: entrypointOwnerSchema,
  })
  .strict();
export const sha = (value: string) => createHash("sha256").update(value).digest("hex");
export function utf16Span(code: string, value: unknown) {
  const selected = astSpan.parse(value),
    bytes = Buffer.from(code);
  const offset = (at: number) =>
    new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(0, at - 1)).length;
  return { start: offset(selected.start), end: offset(selected.end) };
}
export function ownedExport(code: string, name: string) {
  const module = parseSync(code, { syntax: "typescript" });
  const exports = module.body.filter(
    (node) => node.type === "ExportDeclaration" && node.declaration.type === "VariableDeclaration",
  );
  const declarations = exports.flatMap((node) =>
    node.type === "ExportDeclaration" && node.declaration.type === "VariableDeclaration"
      ? node.declaration.declarations
      : [],
  );
  const matches = declarations.filter(
    (node) => node.id.type === "Identifier" && node.id.value === name,
  );
  if (
    matches.length !== 1 ||
    declarations.length !== 1 ||
    exports.length !== 1 ||
    exports[0]?.type !== "ExportDeclaration" ||
    exports[0].declaration.type !== "VariableDeclaration" ||
    exports[0].declaration.kind !== "const"
  )
    throw new Error("unknown owned export multiplicity");
  return matches[0];
}
export function ownedTemplate(code: string) {
  if (parseSync(code, { syntax: "typescript" }).body.length !== 1)
    throw new Error("unknown owned entrypoint module shape");
  const declaration = ownedExport(code, "MERMAID_RUNTIME_ENTRYPOINT");
  if (
    declaration?.init?.type !== "TemplateLiteral" ||
    declaration.init.expressions.length !== 0 ||
    declaration.init.quasis.length !== 1
  )
    throw new Error("unknown owned entrypoint template/export");
  const value = declaration.init.quasis[0]?.cooked;
  if (typeof value !== "string") throw new Error("missing owned entrypoint cooked value");
  return {
    value,
    exportSpan: utf16Span(code, astObject.parse(declaration.id).span),
    literalSpan: utf16Span(code, declaration.init.span),
  };
}

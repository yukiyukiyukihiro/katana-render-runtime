import { z } from "zod";
import { type RuntimeUnusedContext, readUnusedPhysicalSource } from "./runtime-unused-contexts";
import {
  constructorBinding,
  registryBinding,
} from "./runtime-unused-entrypoint-owner-registry-binding";
import {
  base,
  type EntrypointOwner,
  entrypointOwnerPaths,
  entrypointOwnerSchema,
  generatedEntrypointReadSchema,
  ownedTemplate,
  sha,
} from "./runtime-unused-entrypoint-owner-schema";
import { RuntimeUnusedOrigin } from "./runtime-unused-origin";
import { Lines, mapIndex, sourceMapSchema } from "./runtime-unused-source-map";

export {
  type EntrypointOwner,
  entrypointOwnerPaths,
  entrypointOwnerSchema,
  generatedEntrypointReadSchema,
} from "./runtime-unused-entrypoint-owner-schema";
export function readEntrypointOwner(root: string): EntrypointOwner {
  const sources = entrypointOwnerPaths.map((name) => readUnusedPhysicalSource(root, name));
  const producer = sources[0],
    definitionSource = sources[1],
    shared = sources[2],
    registry = sources[3],
    packageSource = sources[4];
  if (!producer || !definitionSource || !shared || !registry || !packageSource)
    throw new Error("missing owned entrypoint source");
  const template = ownedTemplate(producer.code),
    constructorFacts = constructorBinding(definitionSource.code, shared.code);
  z.object({
    imports: z.object({
      "#mermaid/*": z.literal(`./${base}/mermaid/*.ts`),
      "#shared/*": z.literal(`./${base}/shared/*.ts`),
    }),
  }).parse(JSON.parse(packageSource.code));
  const registrySpan = registryBinding(registry.code);
  return entrypointOwnerSchema.parse({
    kind: "owned-mermaid-template",
    definition: "mermaid",
    outputFile: "mermaid-runtime.min.js",
    generatedSource: "@runtime/entrypoint/mermaid",
    rawSourcePath: null,
    exportSymbol: "MERMAID_RUNTIME_ENTRYPOINT",
    pins: entrypointOwnerPaths.map((sourcePath, index) => ({
      sourcePath,
      sourceSha256: sources[index]?.sha256,
    })),
    exportSpan: template.exportSpan,
    registrySpan,
    literalSpan: template.literalSpan,
    ...constructorFacts,
    cookedSha256: sha(template.value),
    generatedValueSha256: sha(template.value.trim()),
  });
}
function prepareEntrypointRead(
  root: string,
  context: RuntimeUnusedContext,
  stage: "assembled" | "normalized",
) {
  if (
    !(context.origin instanceof RuntimeUnusedOrigin) ||
    context.name !== "mermaid" ||
    !context.stages.includes(stage)
  )
    throw new Error("unknown generated entrypoint realm/stage");
  const owner = readEntrypointOwner(root),
    provenance = context.origin.provenance,
    normalization = sourceMapSchema.parse(JSON.parse(provenance.normalizationMap));
  const assembled = normalization.sourcesContent[0];
  if (
    normalization.sources.join("\0") !== "@runtime/assembled" ||
    normalization.sourcesContent.length !== 1 ||
    assembled === undefined
  )
    throw new Error("unknown generated entrypoint normalization");
  const current = new RuntimeUnusedOrigin(structuredClone(provenance), context.origin.raw);
  const entry = current.provenance.entrypoint,
    value = readUnusedPhysicalSource(root, entrypointOwnerPaths[0]).code;
  const trimmed = ownedTemplate(value).value.trim();
  if (
    entry.rawSourcePath !== null ||
    entry.definition !== owner.definition ||
    entry.source !== owner.generatedSource ||
    entry.sourceSha256 !== owner.generatedValueSha256 ||
    assembled.slice(entry.assembledRange.start, entry.assembledRange.end) !== trimmed
  )
    throw new Error("generated entrypoint owner bytes differ");
  const table =
    stage === "normalized"
      ? mapIndex(
          normalization,
          new Lines(provenance.code),
          new Map([["@runtime/assembled", new Lines(assembled)]]),
        )
      : null;
  return { owner, entry, table };
}
export function entrypointReads(
  root: string,
  context: RuntimeUnusedContext,
  stage: "assembled" | "normalized",
) {
  let prepared: ReturnType<typeof prepareEntrypointRead> | undefined;
  return (generatedStart: number, generatedEnd: number) => {
    prepared ??= prepareEntrypointRead(root, context, stage);
    const { owner, entry, table } = prepared;
    return readEntrypointSpan(owner, entry.assembledRange, table, generatedStart, generatedEnd);
  };
}
function readEntrypointSpan(
  owner: EntrypointOwner,
  range: { start: number; end: number },
  table: ReturnType<typeof mapIndex> | null,
  generatedStart: number,
  generatedEnd: number,
) {
  const start = table?.get(generatedStart)?.offset ?? generatedStart;
  if (
    generatedStart >= generatedEnd ||
    start < range.start ||
    start + generatedEnd - generatedStart > range.end
  )
    throw new Error("generated read outside entrypoint range");
  for (let at = generatedStart; at < generatedEnd; at++) {
    const link = table?.get(at);
    if (
      table &&
      (link?.source !== "@runtime/assembled" || link.offset !== start + at - generatedStart)
    )
      throw new Error("unmapped generated entrypoint read");
  }
  return generatedEntrypointReadSchema.parse({
    kind: "generated-entrypoint",
    rawSourcePath: null,
    generatedStart,
    generatedEnd,
    entryValueStart: start - range.start,
    entryValueEnd: start - range.start + generatedEnd - generatedStart,
    generatedValueSha256: owner.generatedValueSha256,
    owner,
  });
}

import { createHash } from "node:crypto";
import { z } from "zod";
import {
  type BrowserUnusedProgram,
  nodeFunctionRoute,
} from "./runtime-unused-origin-browser-program";
import {
  compilerExpression,
  nodeFunctionParameters,
} from "./runtime-unused-origin-compiler-expression";
import type { RawUnusedSource } from "./runtime-unused-origin-diagnostic-schema";
import {
  assembleNodeFunctionResource,
  inspectNodeFunctionPrograms,
} from "./runtime-unused-origin-inspect-node-programs";
export function nodeFunctionRuntimeAst(
  programs: readonly BrowserUnusedProgram[],
  raw: ReadonlyMap<string, RawUnusedSource>,
  code: string,
) {
  const body = programs
    .slice(1)
    .map((program) => {
      const source = raw.get(program.sourcePath);
      if (!source) throw new Error("missing node Function program resource");
      return source.code.slice(program.start, program.end);
    })
    .join("\n");
  const runtimeAst = compilerExpression(
    `(function(${nodeFunctionParameters.join(",")}){\n${body}\n});`,
  );
  if (compilerExpression(code) !== runtimeAst) throw new Error("node Function runtime AST changed");
  const runtimeAstSha256 = createHash("sha256").update(runtimeAst).digest("hex");
  return runtimeAstSha256;
}
export const nodeFunctionRangeSchema = z
  .object({ start: z.number().int().nonnegative(), end: z.number().int().nonnegative() })
  .strict();
export const nodeFunctionSourceSchema = z
  .object({ sourcePath: z.string(), sourceSha256: z.string().regex(/^[a-f0-9]{64}$/) })
  .strict();
export function verifyNodeFunctionRoute(raw: ReadonlyMap<string, RawUnusedSource>) {
  for (const binding of nodeFunctionRoute) {
    const source = raw.get(binding.sourcePath);
    if (
      !source ||
      source.sha256 !== binding.sourceSha256 ||
      createHash("sha256").update(Buffer.from(source.code)).digest("hex") !== binding.sourceSha256
    )
      throw new Error("changed node Function route input");
  }
}
const nodeFunctionProgramSchema = nodeFunctionSourceSchema
  .extend({
    mode: z.literal("node-function-test"),
    role: z.enum(["node-function-parameters", "node-function-body", "node-function-return"]),
    start: z.number().int().nonnegative(),
    end: z.number().int().nonnegative(),
    removals: z.array(nodeFunctionRangeSchema),
    data: z.null(),
    runtimeAstSha256: z.string().regex(/^[a-f0-9]{64}$/),
    callAstSha256: z.string().regex(/^[a-f0-9]{64}$/),
    callerRange: nodeFunctionSourceSchema.extend(nodeFunctionRangeSchema.shape).strict(),
    consumerRoute: z.array(nodeFunctionSourceSchema),
  })
  .strict();
export function verifyNodeFunctionProvenance(
  programs: readonly BrowserUnusedProgram[],
  raw: ReadonlyMap<string, RawUnusedSource>,
  code: string,
) {
  verifyNodeFunctionRoute(raw);
  const producer = raw.get(nodeFunctionRoute[0].sourcePath);
  if (!producer) throw new Error("missing node Function provenance source");
  const resource = assembleNodeFunctionResource(raw);
  const expected = inspectNodeFunctionPrograms(producer, resource);
  const runtimeAstSha256 = nodeFunctionRuntimeAst(expected, raw, code);
  const bound = expected.map((program) => ({ ...program, runtimeAstSha256 }));
  if (
    JSON.stringify(programs.map((program) => nodeFunctionProgramSchema.parse(program))) !==
    JSON.stringify(bound.map((program) => nodeFunctionProgramSchema.parse(program)))
  )
    throw new Error("changed node Function provenance metadata");
}
export type SharedSvgPhysicalSource = {
  sourcePath: string;
  sourceSha256: string;
  code: string;
  sha256: string;
};
export const sharedSvgCaptureRoute = [
  {
    sourcePath: "scripts/mermaid/official-renderer-capture-config.ts",
    sourceSha256: "527552f236e0b61c47c1fc4764cce41aeabfa25079d1553239869c15665ca048",
  },
  {
    sourcePath: "scripts/mermaid/rasterize-svg-dir-capture.ts",
    sourceSha256: "1a23150ba08092d03646b9af8b6c87e666e2cd6c8b77787de2d39c0a36745414",
  },
  {
    sourcePath: "scripts/mermaid/raster-capture-observation-snapshot.ts",
    sourceSha256: "7f1e10bde13b1279444b80509608bfc96d1c4fa09cdfb87653663ad879948d06",
  },
  {
    sourcePath: "scripts/mermaid/official-renderer-types.ts",
    sourceSha256: "ad6ffbaeb81391e463a66aa8a3aad987e5c0df12124e83ea59632238880f5e2d",
  },
  {
    sourcePath: "scripts/mermaid/rasterize-svg-dir.ts",
    sourceSha256: "78b99742590e057fb5aa66cbf40c1ed8d59492971671b7a4f4f4e59f3f658f02",
  },
  {
    sourcePath: "scripts/mermaid/rasterize-svg-dir-raster-capture-html.ts",
    sourceSha256: "2ed1b6ff7c41e60b0910aafd77f0271302ec92f964bf48681e6af3363da6e681",
  },
  {
    sourcePath: "scripts/mermaid/raster-capture-observation.ts",
    sourceSha256: "9c625aad41c428524ec92232d84e600c5fb70e005fb90f09d82a76396a20bba6",
  },
] as const;
export function sharedSvgSemanticSha256(node: Record<string, unknown>) {
  return createHash("sha256")
    .update(
      JSON.stringify(node, (key, value: unknown) =>
        ["span", "ctxt", "raw"].includes(key)
          ? undefined
          : key === "spread" && value !== null
            ? true
            : value,
      ),
    )
    .digest("hex");
}

import type { parseSync } from "@swc/core";
import { z } from "zod";
import {
  astObject,
  type BrowserUnusedProgram,
  browserAstNodes,
} from "./runtime-unused-origin-browser-program";
import type { RawUnusedSource } from "./runtime-unused-origin-diagnostic-schema";
import {
  nodeFunctionRangeSchema,
  nodeFunctionSourceSchema,
} from "./runtime-unused-origin-node-ast";
import { inspectSharedSvgCaptureProgram } from "./runtime-unused-origin-shared-svg-caller";
export const sharedSvgProgramSchema = nodeFunctionSourceSchema
  .extend({
    role: z.literal("callback"),
    mode: z.literal("shared-svg-capture"),
    start: z.number().int().nonnegative(),
    end: z.number().int().nonnegative(),
    removals: z.array(nodeFunctionRangeSchema),
    data: z.string(),
    runtimeAstSha256: z.string().regex(/^[a-f0-9]{64}$/),
    callAstSha256: z.string().regex(/^[a-f0-9]{64}$/),
    consumerRoute: z.array(nodeFunctionSourceSchema),
    captureCallers: z.array(
      nodeFunctionSourceSchema
        .extend(nodeFunctionRangeSchema.shape)
        .extend({
          callAstSha256: z.string().regex(/^[a-f0-9]{64}$/),
          mode: z.enum(["officialFallback", "strictViewBox"]),
          strictSource: z.string(),
        })
        .strict(),
    ),
  })
  .strict();
export function verifySharedSvgCaptureProvenance(
  programs: readonly BrowserUnusedProgram[],
  raw: ReadonlyMap<string, RawUnusedSource>,
) {
  const expected = inspectSharedSvgCaptureProgram(raw);
  if (
    programs.length !== 1 ||
    !programs[0] ||
    JSON.stringify(sharedSvgProgramSchema.parse(programs[0])) !==
      JSON.stringify(sharedSvgProgramSchema.parse(expected))
  )
    throw new Error("changed shared SVG provenance metadata");
}
export const sequenceVmPaths = [
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/svg_sequence_activation_fixes_preamble.js",
  "scripts/mermaid/svg_sequence_activation_fixes_test.ts",
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/svg_sequence_activation_user_app_layout.js",
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/svg_sequence_activation_ja_layout.js",
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/svg_sequence_activation_fixes.js",
] as const;
export function verifySequenceVmImports(module: ReturnType<typeof parseSync>) {
  const imports = module.body.filter((statement) => statement.type === "ImportDeclaration");
  const names = [
    ["expect", "test"],
    ["createHash"],
    ["readFileSync"],
    ["createContext", "runInContext"],
  ];
  if (
    imports.length !== names.length ||
    imports.some(
      (statement, index) =>
        (index < 2 && statement.source.value !== ["bun:test", "node:crypto"][index]) ||
        statement.typeOnly ||
        statement.specifiers
          .map((specifier) =>
            specifier.type === "ImportSpecifier" && !specifier.isTypeOnly
              ? specifier.local.value
              : "",
          )
          .join("/") !== names[index]?.join("/"),
    )
  )
    throw new Error("unknown sequence VM import/SDK namespace shape");
  if (
    browserAstNodes(module).some(
      ({ node }) =>
        node.type === "CallExpression" &&
        (astObject.parse(node.callee).type === "Import" ||
          astObject.parse(node.callee).value === "require" ||
          (astObject.parse(node.callee).type === "MemberExpression" &&
            astObject.parse(astObject.parse(node.callee).property).value === "getBuiltinModule")),
    )
  )
    throw new Error("unknown sequence VM dynamic SDK loader");
}

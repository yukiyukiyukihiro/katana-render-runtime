import { createHash } from "node:crypto";
import { parseSync, transformSync } from "@swc/core";
import { z } from "zod";
import {
  astObject,
  browserAstNodes,
  nodeFunctionSpan,
} from "./runtime-unused-origin-browser-program";
import {
  callbackTypeRemovals,
  eraseCallbackTypes,
} from "./runtime-unused-origin-callback-type-removals";
import type { SharedSvgPhysicalSource } from "./runtime-unused-origin-node-ast";
import { commonDeclarationTargets } from "./runtime-unused-origin-page-receiver";
import {
  sharedSvgCaptureDataBinding,
  sharedSvgCaptureFunction,
  sharedSvgFunction,
} from "./runtime-unused-origin-shared-svg";
export function inspectSharedSvgCaptureCallback(code: string) {
  const { module, owner, call } = sharedSvgFunction(code);
  const args = z.array(z.object({ spread: z.null(), expression: astObject })).parse(call.arguments);
  const callback = args[0]?.expression;
  const data = args[1]?.expression;
  if (args.length !== 2 || callback?.type !== "Identifier" || data?.type !== "ObjectExpression")
    throw new Error("unknown shared SVG callback/data");
  const selected = sharedSvgCaptureFunction(module, callback, owner);
  sharedSvgCaptureDataBinding(owner, selected, data);
  const span = (value: unknown) => nodeFunctionSpan(code, module.span.start, value);
  const range = span(selected.span),
    dataRange = span(data.span);
  const removals = callbackTypeRemovals(selected, (at) => span({ start: at, end: at }).start);
  const runtimeAst = eraseCallbackTypes(code, range.start, range.end, removals);
  const compiled = transformSync(`(${code.slice(range.start, range.end)});`, {
    jsc: { parser: { syntax: "typescript" }, target: "es2022" },
  }).code;
  if (!sharedSvgCallbackHasClosedGlobals(compiled))
    throw new Error("shared SVG callback has free host closure");
  return {
    ...range,
    removals,
    data: code.slice(dataRange.start, dataRange.end),
    runtimeAstSha256: createHash("sha256").update(runtimeAst).digest("hex"),
    callAstSha256: createHash("sha256").update(JSON.stringify(call)).digest("hex"),
  };
}
function sharedSvgCallbackHasClosedGlobals(compiled: string): boolean {
  const ast = parseSync(compiled, { syntax: "ecmascript" }),
    nodes = browserAstNodes(ast),
    bindings = sharedSvgCallbackBindingContexts(nodes);
  return nodes.every(({ node }) => sharedSvgIdentifierIsBound(node, bindings));
}
function sharedSvgCallbackBindingContexts(nodes: ReturnType<typeof browserAstNodes>): Set<number> {
  const bindings = new Set<number>();
  for (const { node } of nodes) {
    for (const target of sharedSvgDeclarationTargets(node))
      for (const { node: identifier } of browserAstNodes(target))
        if (identifier.type === "Identifier" && typeof identifier.ctxt === "number")
          bindings.add(identifier.ctxt);
  }
  return bindings;
}
function sharedSvgDeclarationTargets(node: Record<string, unknown>): unknown[] {
  if (node.type === "FunctionDeclaration" || node.type === "FunctionExpression")
    return [node.identifier];
  return commonDeclarationTargets(node);
}
function sharedSvgIdentifierIsBound(node: Record<string, unknown>, bindings: Set<number>): boolean {
  if (node.type !== "Identifier" || typeof node.ctxt !== "number" || node.ctxt === 0) return true;
  if (bindings.has(node.ctxt)) return true;
  return (
    node.ctxt === 1 &&
    [
      "Array",
      "DOMParser",
      "Error",
      "Math",
      "Node",
      "Number",
      "String",
      "document",
      "undefined",
    ].includes(String(node.value))
  );
}
export function sharedSvgLiveRoute(sources: readonly SharedSvgPhysicalSource[]) {
  return sources.map(({ sourcePath, sha256 }) => ({ sourcePath, sourceSha256: sha256 }));
}

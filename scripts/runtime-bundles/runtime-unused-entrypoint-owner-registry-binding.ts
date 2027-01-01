import { parseSync } from "@swc/core";
import { z } from "zod";
import {
  definitionExpressions,
  rejectOwnedWrites,
} from "./runtime-unused-entrypoint-owner-definition-expressions";
import { ownedExport, utf16Span } from "./runtime-unused-entrypoint-owner-schema";
import { verifySharedConstructor } from "./runtime-unused-entrypoint-owner-shared-constructor";
import { astObject } from "./runtime-unused-origin";
export function constructorBinding(code: string, shared: string) {
  const module = parseSync(code, { syntax: "typescript" });
  if (
    module.body.length !== 6 ||
    module.body.slice(0, 3).some((node) => node.type !== "ImportDeclaration") ||
    module.body[3]?.type !== "VariableDeclaration" ||
    module.body[4]?.type !== "ExportDeclaration" ||
    module.body[5]?.type !== "FunctionDeclaration" ||
    module.body[5].identifier?.value !== "mermaidRuntimeFragments"
  )
    throw new Error("unknown owned definition module shape");
  const factory = ownedExport(code, "MermaidRuntimeBundleDefinition");
  if (factory?.init?.type !== "ObjectExpression")
    throw new Error("unknown owned definition factory export");
  const method = factory.init.properties[0];
  if (
    factory.init.properties.length !== 1 ||
    method?.type !== "MethodProperty" ||
    method.key.type !== "Identifier" ||
    method.key.value !== "create" ||
    method.params.length !== 0 ||
    method.async ||
    method.generator ||
    method.body?.stmts.length !== 1 ||
    method.body.stmts[0]?.type !== "ReturnStatement"
  )
    throw new Error("unknown owned definition factory return");
  const call = astObject.parse(method.body.stmts[0].argument);
  if (
    call.type !== "NewExpression" ||
    astObject.parse(call.callee).type !== "Identifier" ||
    astObject.parse(call.callee).value !== "RuntimeBundleDefinition"
  )
    throw new Error("unknown owned definition constructor");
  const argumentsList = z.array(astObject).parse(call.arguments);
  if (argumentsList.some((argument) => argument.spread !== null))
    throw new Error("unknown owned definition constructor spread");
  const args = argumentsList.map((argument) => astObject.parse(argument.expression));
  if (
    args.length !== 4 ||
    args[0]?.type !== "StringLiteral" ||
    args[0].value !== "mermaid" ||
    args[1]?.type !== "StringLiteral" ||
    args[1].value !== "mermaid-runtime.min.js" ||
    args[3]?.type !== "Identifier" ||
    args[3].value !== "MERMAID_RUNTIME_ENTRYPOINT"
  )
    throw new Error("owned definition constructor argument differs");
  definitionExpressions(module, args[2]);
  rejectOwnedWrites(module);
  verifySharedConstructor(shared);
  return {
    constructorSpan: utf16Span(code, astObject.parse(call.callee).span),
    argumentSpan: utf16Span(code, args[3].span),
  };
}
export function registryBinding(code: string) {
  const module = parseSync(code, { syntax: "typescript" });
  if (
    module.body.length !== 6 ||
    module.body.slice(0, 5).some((node) => node.type !== "ImportDeclaration") ||
    module.body[5]?.type !== "ExportDeclaration"
  )
    throw new Error("unknown owned registry module shape");
  const entry = module.body.find(
    (node) =>
      node.type === "ExportDeclaration" &&
      node.declaration.type === "FunctionDeclaration" &&
      node.declaration.identifier?.value === "runtimeBundleDefinitions",
  );
  if (
    entry?.type !== "ExportDeclaration" ||
    entry.declaration.type !== "FunctionDeclaration" ||
    entry.declaration.params.length !== 0 ||
    entry.declaration.async ||
    entry.declaration.generator ||
    entry.declaration.body?.stmts.length !== 1 ||
    entry.declaration.body.stmts[0]?.type !== "ReturnStatement"
  )
    throw new Error("owned registry factory return differs");
  const array = astObject.parse(entry.declaration.body.stmts[0].argument);
  if (array.type !== "ArrayExpression") throw new Error("owned registry factory inventory differs");
  const elements = z.array(astObject).parse(array.elements);
  if (elements.length !== 4 || elements.some((element) => element.spread !== null))
    throw new Error("owned registry factory inventory differs");
  const expected = [
    "MermaidRuntimeBundleDefinition",
    "DrawioRuntimeBundleDefinition",
    "ZenumlRuntimeBundleDefinition",
    "MathJaxRuntimeBundleDefinition",
  ];
  for (const [index, element] of elements.entries()) {
    const call = astObject.parse(element.expression),
      member = astObject.parse(call.callee);
    if (
      call.type !== "CallExpression" ||
      z.array(astObject).parse(call.arguments).length !== 0 ||
      member.type !== "MemberExpression" ||
      astObject.parse(member.object).type !== "Identifier" ||
      astObject.parse(member.object).value !== expected[index] ||
      astObject.parse(member.property).type !== "Identifier" ||
      astObject.parse(member.property).value !== "create"
    )
      throw new Error("unknown owned registry call expression");
  }
  const element = z.array(astObject).parse(array.elements)[0],
    call = astObject.parse(element?.expression),
    member = astObject.parse(call.callee),
    object = astObject.parse(member.object);
  if (
    call.type !== "CallExpression" ||
    z.array(astObject).parse(call.arguments).length !== 0 ||
    member.type !== "MemberExpression" ||
    object.type !== "Identifier" ||
    object.value !== "MermaidRuntimeBundleDefinition" ||
    astObject.parse(member.property).value !== "create"
  )
    throw new Error("owned registry Mermaid factory differs");
  return utf16Span(code, object.span);
}

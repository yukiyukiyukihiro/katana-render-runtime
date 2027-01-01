import type { parseSync } from "@swc/core";
import { z } from "zod";
import { astObject, astSpan, browserAstNodes } from "./runtime-unused-origin";
export function definitionExpressions(module: ReturnType<typeof parseSync>, fragments: unknown) {
  const constant = module.body[3],
    helper = module.body[5];
  if (
    constant?.type !== "VariableDeclaration" ||
    constant.kind !== "const" ||
    constant.declarations.length !== 1 ||
    constant.declarations[0]?.id.type !== "Identifier" ||
    constant.declarations[0].id.value !== "MERMAID_JS_RUNTIME" ||
    constant.declarations[0].init?.type !== "StringLiteral" ||
    helper?.type !== "FunctionDeclaration" ||
    helper.async ||
    helper.generator ||
    helper.params.length !== 0 ||
    helper.body?.stmts.length !== 1 ||
    helper.body.stmts[0]?.type !== "ReturnStatement"
  )
    throw new Error("unknown owned fragment factory shape");
  const array = astObject.parse(fragments),
    elements = z.array(astObject).parse(array.elements);
  if (
    array.type !== "ArrayExpression" ||
    elements.length !== 2 ||
    elements.some((e) => e.spread === null)
  )
    throw new Error("unknown owned fragment composition");
  const calls = elements.map((e) => astObject.parse(e.expression));
  const first = calls[0],
    second = calls[1];
  if (
    first?.type !== "CallExpression" ||
    second?.type !== "CallExpression" ||
    z.array(astObject).parse(first.arguments).length !== 0 ||
    z.array(astObject).parse(second.arguments).length !== 0 ||
    astObject.parse(first.callee).type !== "MemberExpression" ||
    astObject.parse(astObject.parse(first.callee).object).type !== "Identifier" ||
    astObject.parse(astObject.parse(first.callee).object).value !== "SharedDomFragments" ||
    astObject.parse(astObject.parse(first.callee).property).type !== "Identifier" ||
    astObject.parse(astObject.parse(first.callee).property).value !== "all" ||
    astObject.parse(second.callee).type !== "Identifier" ||
    astObject.parse(second.callee).value !== "mermaidRuntimeFragments"
  )
    throw new Error("unknown owned fragment composition calls");
  const returned = astObject.parse(helper.body.stmts[0].argument);
  if (returned.type !== "ArrayExpression") throw new Error("unknown owned fragment inventory");
  for (const element of z.array(astObject).parse(returned.elements)) {
    const call = astObject.parse(element.expression),
      member = astObject.parse(call.callee);
    const args = z.array(astObject).parse(call.arguments);
    const label = astObject.parse(args[0]?.expression),
      source = astObject.parse(args[1]?.expression);
    if (
      element.spread !== null ||
      call.type !== "CallExpression" ||
      member.type !== "MemberExpression" ||
      astObject.parse(member.object).type !== "Identifier" ||
      astObject.parse(member.object).value !== "RuntimeFragmentFactory" ||
      astObject.parse(member.property).type !== "Identifier" ||
      astObject.parse(member.property).value !== "verbatim" ||
      args.length !== 2 ||
      args.some((a) => a.spread !== null) ||
      label.type !== "StringLiteral" ||
      source.type !== "TemplateLiteral" ||
      z.array(astObject).parse(source.expressions).length !== 1 ||
      astObject.parse(z.array(astObject).parse(source.expressions)[0]).type !== "Identifier" ||
      astObject.parse(z.array(astObject).parse(source.expressions)[0]).value !==
        "MERMAID_JS_RUNTIME" ||
      z.array(astObject).parse(source.quasis).length !== 2
    )
      throw new Error("unknown owned fragment call expression");
    calls.push(call);
  }
  const spans = calls.map((call) => astSpan.parse(call.span).start);
  if (
    browserAstNodes(module).some(
      ({ node }) =>
        node.type === "CallExpression" && !spans.includes(astSpan.parse(node.span).start),
    )
  )
    throw new Error("unknown owned definition call expression");
}
export function rejectOwnedWrites(module: ReturnType<typeof parseSync>) {
  if (
    browserAstNodes(module).some(
      ({ node }) =>
        node.type === "AssignmentExpression" ||
        node.type === "UpdateExpression" ||
        (node.type === "UnaryExpression" && node.operator === "delete"),
    )
  )
    throw new Error("owned definition has an unsupported mutation");
}

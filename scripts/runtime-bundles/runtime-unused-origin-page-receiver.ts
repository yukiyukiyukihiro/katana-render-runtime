import { z } from "zod";
import { astObject, astSpan, browserAstNodes } from "./runtime-unused-origin-browser-program";
import { pageIdentifier } from "./runtime-unused-origin-compiler-expression";
import {
  methodPageParameter,
  pagePickEvaluateType,
} from "./runtime-unused-origin-shared-svg-selected-nodes";
export function importedPageHandle(nodes: readonly { node: Record<string, unknown> }[]) {
  const imports = nodes.filter(({ node }) => node.type === "ImportDeclaration");
  const bindings = imports.flatMap(({ node }) => {
    const source = astObject.parse(node.source);
    if (source.value !== "./official-renderer-types" || node.typeOnly !== true) return [];
    return z
      .array(astObject)
      .parse(node.specifiers)
      .filter((specifier) => {
        if (specifier.type !== "ImportSpecifier") return false;
        const imported = specifier.imported === null ? specifier.local : specifier.imported;
        return astObject.parse(imported).value === "PageHandle";
      })
      .map((specifier) => pageIdentifier.parse(specifier.local));
  });
  if (bindings.length !== 1 || !bindings[0]) throw new Error("unknown PageHandle import binding");
  return bindings[0];
}
export function forbiddenPageBinding(
  owner: Record<string, unknown>,
  binding: z.infer<typeof pageIdentifier>,
) {
  return browserAstNodes(owner).some(({ node }) => {
    const targets = pageBindingTargets(node);
    return targets.some((target) =>
      browserAstNodes(target).some(({ node: identifier }) => {
        if (identifier.type !== "Identifier" || identifier.value !== binding.value) return false;
        const span = astSpan.parse(identifier.span);
        return span.start !== binding.span.start || span.end !== binding.span.end;
      }),
    );
  });
}
export function validatePageReceiver(
  imported: z.infer<typeof pageIdentifier>,
  member: Record<string, unknown>,
  owner: Record<string, unknown> | null,
  pickEvaluate: boolean | "captureViewport" = false,
) {
  const parameter = methodPageParameter(owner);
  const binding = pageIdentifier.parse(parameter),
    receiver = pageIdentifier.parse(member.object);
  const annotation = astObject.parse(astObject.parse(parameter.typeAnnotation).typeAnnotation);
  const type =
    pickEvaluate === true
      ? pagePickEvaluateType(annotation)
      : pickEvaluate === "captureViewport"
        ? pagePickCaptureViewportType(annotation)
        : pageIdentifier.parse(annotation.typeName);
  if (
    annotation.type !== "TsTypeReference" ||
    type.value !== imported.value ||
    type.ctxt !== imported.ctxt ||
    parameter.optional === true
  )
    throw new Error("unknown PageHandle parameter type binding");
  if (binding.value !== receiver.value || binding.ctxt !== receiver.ctxt)
    throw new Error("page callback receiver differs from actual parameter");
  if (!owner || forbiddenPageBinding(owner, binding))
    throw new Error("page callback parameter shadow/reassignment");
}
function pageBindingTargets(node: Record<string, unknown>): unknown[] {
  if (node.type === "AssignmentExpression") return [node.left];
  if (node.type === "UpdateExpression") return [node.argument];
  return commonDeclarationTargets(node);
}
export function commonDeclarationTargets(node: Record<string, unknown>): unknown[] {
  switch (node.type) {
    case "VariableDeclarator":
      return [node.id];
    case "Parameter":
      return [node.pat];
    case "CatchClause":
      return [node.param];
    case "ArrowFunctionExpression":
      return z.array(z.unknown()).parse(node.params);
    default:
      return [];
  }
}
function pagePickCaptureViewportType(annotation: Record<string, unknown>) {
  const name = pageIdentifier.parse(annotation.typeName),
    args = z.array(astObject).parse(astObject.parse(annotation.typeParams).params),
    first = args[0],
    second = args[1];
  const members = second?.type === "TsUnionType" ? z.array(astObject).parse(second.types) : [];
  if (
    name.value !== "Pick" ||
    name.ctxt !== 1 ||
    args.length !== 2 ||
    first?.type !== "TsTypeReference" ||
    members.length !== 2 ||
    members.some(
      (member) =>
        member.type !== "TsLiteralType" || astObject.parse(member.literal).type !== "StringLiteral",
    ) ||
    members.map((member) => astObject.parse(member.literal).value).join("/") !==
      "evaluate/setViewportSize"
  )
    throw new Error("unknown PageHandle capture viewport Pick members");
  return pageIdentifier.parse(first.typeName);
}

import { parseSync } from "@swc/core";
import { z } from "zod";
import { astObject, browserAstNodes } from "./runtime-unused-origin-browser-program";
import { pageIdentifier } from "./runtime-unused-origin-compiler-expression";
import {
  forbiddenPageBinding,
  importedPageHandle,
  validatePageReceiver,
} from "./runtime-unused-origin-page-receiver";
export function sharedSvgFunction(code: string) {
  const module = parseSync(code, { syntax: "typescript" });
  const exports = module.body.filter(
    (node) =>
      node.type === "ExportDeclaration" &&
      node.declaration.type === "FunctionDeclaration" &&
      node.declaration.identifier?.value === "resizeSvgCapture",
  );
  const selected = exports[0];
  if (
    exports.length !== 1 ||
    !selected ||
    selected.type !== "ExportDeclaration" ||
    selected.declaration.type !== "FunctionDeclaration"
  )
    throw new Error("unknown shared SVG function export");
  const owner = astObject.parse(selected.declaration);
  const nodes = browserAstNodes(owner, "resizeSvgCapture", owner);
  const members = nodes.filter(
    ({ node }) =>
      node.type === "MemberExpression" &&
      astObject.parse(node.object).type === "Identifier" &&
      astObject.parse(node.object).value === "page" &&
      astObject.parse(node.property).value === "evaluate",
  );
  const member = members[0]?.node;
  if (members.length !== 1 || !member) throw new Error("unknown shared SVG evaluate site");
  validatePageReceiver(importedPageHandle(browserAstNodes(module)), member, owner, true);
  const call = nodes.find(
    ({ node }) =>
      node.type === "CallExpression" && JSON.stringify(node.callee) === JSON.stringify(member),
  )?.node;
  if (!call) throw new Error("escaped shared SVG evaluate call");
  return { module, owner, call };
}
export function sharedSvgCaptureFunction(
  module: unknown,
  callback: Record<string, unknown>,
  owner: Record<string, unknown>,
) {
  const reference = pageIdentifier.parse(callback),
    declarations = sharedSvgFunctionDeclarations(module),
    matches = declarations.filter(
      ({ declaration }) => astObject.parse(declaration.identifier).value === "sizeSvgCapture",
    ),
    selected = matches[0];
  if (
    reference.value !== "sizeSvgCapture" ||
    matches.length !== 1 ||
    !selected ||
    astObject.parse(selected.declaration.identifier).ctxt !== reference.ctxt ||
    forbiddenPageBinding(owner, reference)
  )
    throw new Error("unknown/shared SVG callback binding");
  return selected.declaration;
}
function sharedSvgFunctionDeclarations(module: unknown) {
  return z
    .array(astObject)
    .parse(astObject.parse(module).body)
    .flatMap((statement) => {
      if (statement.type === "FunctionDeclaration")
        return [{ declaration: statement, local: true }];
      if (statement.type !== "ExportDeclaration") return [];
      const declaration = astObject.parse(statement.declaration);
      return declaration.type === "FunctionDeclaration" ? [{ declaration, local: false }] : [];
    });
}
export function sharedSvgCaptureDataBinding(
  owner: Record<string, unknown>,
  callback: Record<string, unknown>,
  data: Record<string, unknown>,
) {
  const properties = z.array(astObject).parse(data.properties);
  if (
    !sharedSvgCaptureDataMatchesOwner(owner, properties) ||
    !sharedSvgCapturePatternMatches(callback)
  )
    throw new Error("changed shared SVG serialized parameter binding");
}
function sharedSvgCaptureDataMatchesOwner(
  owner: Record<string, unknown>,
  properties: Record<string, unknown>[],
) {
  const outerNames = z
    .array(astObject)
    .parse(owner.params)
    .slice(1)
    .map((parameter) => pageIdentifier.parse(parameter.pat));
  const identifiers = properties.slice(0, 2).map((property) => pageIdentifier.parse(property));
  const rawSvg = properties[2] ? astObject.parse(properties[2]) : undefined;
  if (
    properties.length !== 3 ||
    outerNames.map(({ value }) => value).join("/") !== "strict/mode" ||
    identifiers.map(({ value }) => value).join("/") !== "strict/mode" ||
    identifiers.some((property, index) => property.ctxt !== outerNames[index]?.ctxt) ||
    !rawSvg ||
    rawSvg.type !== "KeyValueProperty" ||
    astObject.parse(rawSvg.key).type !== "Identifier" ||
    astObject.parse(rawSvg.key).value !== "rawSvg" ||
    astObject.parse(rawSvg.value).type !== "NullLiteral"
  )
    return false;
  return true;
}
function sharedSvgCapturePatternMatches(callback: Record<string, unknown>): boolean {
  const params = z.array(astObject).parse(callback.params);
  if (params.length !== 1) return false;
  const pattern = astObject.parse(params[0]?.pat),
    properties = z.array(astObject).parse(pattern.properties);
  return (
    pattern.type === "ObjectPattern" &&
    properties.length === 3 &&
    properties.every(
      (property) => property.type === "AssignmentPatternProperty" && property.value === null,
    ) &&
    properties.map((property) => pageIdentifier.parse(property.key).value).join("/") ===
      "strict/mode/rawSvg"
  );
}

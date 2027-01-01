import { parseSync } from "@swc/core";
import { z } from "zod";
import { rejectOwnedWrites } from "./runtime-unused-entrypoint-owner-definition-expressions";
import { verifySharedFragments } from "./runtime-unused-entrypoint-owner-shared-fragments";
import { astObject, browserAstNodes } from "./runtime-unused-origin";
export function verifySharedConstructor(shared: string) {
  const sharedModule = parseSync(shared, { syntax: "typescript" });
  if (
    sharedModule.body.some(
      (node) =>
        node.type !== "ExportDeclaration" ||
        ![
          "TsTypeAliasDeclaration",
          "TsInterfaceDeclaration",
          "ClassDeclaration",
          "VariableDeclaration",
        ].includes(node.declaration.type),
    )
  )
    throw new Error("unknown owned constructor module shape");
  verifySharedFragments(shared);
  rejectOwnedWrites(sharedModule);
  if (
    browserAstNodes(sharedModule).some(({ node }) =>
      ["CallExpression", "NewExpression", "AwaitExpression", "YieldExpression"].includes(
        String(node.type),
      ),
    )
  )
    throw new Error("unknown owned constructor expression");
  const classes = sharedModule.body.flatMap((node) =>
    node.type === "ExportDeclaration" && node.declaration.type === "ClassDeclaration"
      ? [node.declaration]
      : [],
  );
  if (
    classes.length !== 1 ||
    classes[0]?.identifier?.value !== "RuntimeBundleDefinition" ||
    classes[0].superClass !== null ||
    classes[0].body.length !== 1 ||
    classes[0].body[0]?.type !== "Constructor"
  )
    throw new Error("unknown owned constructor class shape");
  const constructors = browserAstNodes(sharedModule).filter(
    ({ node }) => node.type === "Constructor",
  );
  const ctor = constructors[0]?.node;
  if (
    constructors.length !== 1 ||
    !ctor ||
    z.array(z.unknown()).parse(astObject.parse(ctor.body).stmts).length !== 0
  )
    throw new Error("owned constructor mutates entrypoint");
  verifyConstructorParameters(ctor.params);
}
function verifyConstructorParameters(value: unknown) {
  const parameters = z.array(astObject).parse(value);
  const names = ["name", "outputFile", "fragments", "entrypoint", "bundledEntryPath"];
  if (parameters.length !== names.length)
    throw new Error("owned constructor property inventory differs");
  for (const [index, parameter] of parameters.entries()) {
    if (parameter.type !== "TsParameterProperty" || parameter.readonly !== true)
      throw new Error("owned constructor readonly property mapping differs");
    if (index === 4) verifyClassicDefault(parameter);
    else {
      const binding = astObject.parse(parameter.param);
      if (binding.type !== "Identifier" || binding.value !== names[index])
        throw new Error("owned constructor property name/order/default differs");
    }
  }
}
function verifyClassicDefault(parameter: unknown) {
  const property = astObject.parse(parameter),
    pattern = astObject.parse(property.param);
  if (
    property.type !== "TsParameterProperty" ||
    property.readonly !== true ||
    pattern.type !== "AssignmentPattern" ||
    astObject.parse(pattern.left).type !== "Identifier" ||
    astObject.parse(pattern.left).value !== "bundledEntryPath" ||
    astObject.parse(pattern.right).type !== "NullLiteral"
  )
    throw new Error("owned constructor classic default differs");
}

import { ownedExport } from "./runtime-unused-entrypoint-owner-schema";
export function verifySharedFragments(shared: string) {
  const factory = ownedExport(shared, "RuntimeFragmentFactory");
  if (factory?.init?.type !== "ObjectExpression" || factory.init.properties.length !== 2)
    throw new Error("unknown owned shared fragment export");
  for (const [index, method] of factory.init.properties.entries()) {
    if (
      method.type !== "MethodProperty" ||
      method.key.type !== "Identifier" ||
      method.key.value !== ["verbatim", "transformed"][index] ||
      method.async ||
      method.generator ||
      method.params.length !== [2, 3][index] ||
      method.params.some(
        (parameter, at) =>
          parameter.pat.type !== "Identifier" ||
          parameter.pat.value !== ["label", "sourcePath", "transform"][at] ||
          (parameter.decorators?.length ?? 0) !== 0,
      ) ||
      method.body?.stmts.length !== 1 ||
      method.body.stmts[0]?.type !== "ReturnStatement" ||
      method.body.stmts[0].argument?.type !== "ObjectExpression"
    )
      throw new Error("unknown owned shared fragment method");
    const properties = method.body.stmts[0].argument.properties;
    if (
      properties.length !== 3 ||
      properties.some((property, at) => {
        const key = ["label", "sourcePath", "transform"][at];
        if (property.type === "Identifier")
          return (at === 2 && index === 0) || property.value !== key;
        return (
          index !== 0 ||
          at !== 2 ||
          property.type !== "KeyValueProperty" ||
          property.key.type !== "Identifier" ||
          property.key.value !== "transform" ||
          property.value.type !== "StringLiteral" ||
          property.value.value !== "verbatim"
        );
      })
    )
      throw new Error("unknown owned shared fragment return");
  }
}

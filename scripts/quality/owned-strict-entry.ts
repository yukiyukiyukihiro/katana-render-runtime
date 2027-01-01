import { parseSync } from "@swc/core";
import { z } from "zod";
import {
  astObject,
  browserAstNodes,
  pageIdentifier,
} from "../runtime-bundles/runtime-unused-origin";
import { strictInputAst, strictInputExpression } from "./owned-strict-ast";
import { strictIdentifierBinding, strictIdentifierOccurrence } from "./owned-strict-bindings";
import { STRICT_CLI_ENTRY } from "./owned-strict-signatures";

export function strictCliHelpReceiver(methods: ReturnType<typeof browserAstNodes>): unknown {
  const owners = methods.filter(
    ({ node, method }) => node.type === "MethodProperty" && method === "exitIfHelp",
  );
  if (owners.length !== 1 || !owners[0]) return undefined;
  const owner = owners[0].node,
    statements = z.array(astObject).parse(astObject.parse(owner.body).stmts),
    test = statements[0];
  if (
    statements.length !== 1 ||
    test?.type !== "IfStatement" ||
    test.alternate !== null ||
    strictInputAst(test.test) !== strictInputAst(strictInputExpression('argv.includes("--help")'))
  )
    return undefined;
  const branch = z.array(astObject).parse(astObject.parse(test.consequent).stmts);
  const log = astObject.parse(branch[0]?.expression),
    exit = astObject.parse(branch[1]?.expression);
  if (
    branch.length !== 2 ||
    branch.some((statement) => statement.type !== "ExpressionStatement") ||
    strictInputAst(log.callee) !==
      strictInputAst(astObject.parse(strictInputExpression('console.log("help")')).callee) ||
    strictInputAst(exit) !== strictInputAst(strictInputExpression("process.exit(0)"))
  )
    return undefined;
  const params = z.array(astObject).parse(owner.params),
    references = browserAstNodes(test.test).filter(
      ({ node }) => node.type === "Identifier" && node.value === "argv",
    );
  if (params.length !== 1 || !params[0] || references.length !== 1 || !references[0])
    return undefined;
  const binding = pageIdentifier.parse(params[0].pat),
    receiver = pageIdentifier.parse(references[0].node);
  return binding.value === "argv" && receiver.ctxt === binding.ctxt
    ? astObject.parse(exit.callee).object
    : undefined;
}

// 起動側の import、再公開、実行順、argv、例外処理は同じモジュールの構文木で固定する。
export function strictCliEntryVerified(source: string): boolean {
  const expected = `import { CliOptions } from "./diagram-update-cli-options";
import { MermaidDiagramUpdate } from "./diagram-update-mermaid";
export { MermaidDiagramUpdate } from "./diagram-update-mermaid";
${STRICT_CLI_ENTRY}`;
  const body = (code: string) => strictInputAst(parseSync(code, { syntax: "typescript" }).body);
  return body(source) === body(expected);
}

export function strictCliParserExportVerified(
  module: Record<string, unknown>,
  parser: Record<string, unknown>,
): boolean {
  const exports = z
    .array(astObject)
    .parse(module.body)
    .filter((stmt) => stmt.type === "ExportDeclaration")
    .map((stmt) => astObject.parse(stmt.declaration));
  const declarations = exports.flatMap((node) =>
    node.type === "VariableDeclaration" && node.kind === "const"
      ? z.array(astObject).parse(node.declarations)
      : [],
  );
  if (!declarations.some((node) => strictIdentifierOccurrence(node.id, parser.id))) return false;
  const allowed = [
    parser.id,
    ...browserAstNodes(parser.init)
      .filter(({ node }) => node.type === "Identifier" && node.value === "CliOptions")
      .map(({ node }) => node),
  ];
  const uses = browserAstNodes(module).filter(
    ({ node }) => node.type === "Identifier" && node.value === "CliOptions",
  );
  return (
    uses.length === allowed.length &&
    uses.every(
      ({ node }) =>
        strictIdentifierBinding(parser.id, node) &&
        allowed.some((reference) => strictIdentifierOccurrence(node, reference)),
    )
  );
}

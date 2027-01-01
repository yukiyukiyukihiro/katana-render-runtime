import { parseSync } from "@swc/core";
import { z } from "zod";
import {
  astObject,
  type BrowserUnusedProgram,
  browserAstNodes,
  nodeFunctionSpan,
} from "./runtime-unused-origin-browser-program";
import { compilerExpression } from "./runtime-unused-origin-compiler-expression";
import type { RawUnusedSource } from "./runtime-unused-origin-diagnostic-schema";
import {
  sequenceVmPaths,
  verifySequenceVmImports,
} from "./runtime-unused-origin-shared-svg-program-schema";

const sequenceVmSymbol = "katanaNormalizeSequenceActivationSvg";
const sequenceSources = [sequenceVmPaths[0], ...sequenceVmPaths.slice(2)];
const sequenceVmLoaded = sequenceSources
  .map((name) => `readFileSync(new URL("../../${name}", import.meta.url), "utf8")`)
  .join(' + "\\n" + ');
const sequenceVmNormalize = `function normalize(svg: string): string {
  const context = createContext({});
  runInContext(SEQUENCE_FIXES, context);
  return (runInContext("${sequenceVmSymbol}", context) as SvgNormalizer)(svg);
}`;
export function inspectSequenceVmOwner(raw: ReadonlyMap<string, RawUnusedSource>) {
  const source = raw.get(sequenceVmPaths[0]),
    caller = raw.get(sequenceVmPaths[1]);
  if (!source || !caller) throw new Error("missing sequence VM physical source");
  const module = parseSync(caller.code, { syntax: "typescript" });
  verifySequenceVmImports(module);
  const nodes = browserAstNodes(module);
  const span = (node: Record<string, unknown>) => nodeFunctionSpan(caller.code, 1, node.span);
  const selected = nodes.filter(
    ({ node }) =>
      node.type === "FunctionDeclaration" && astObject.parse(node.identifier).value === "normalize",
  );
  if (selected.length !== 1 || !selected[0])
    throw new Error("missing/ambiguous sequence VM consumer");
  const callerRange = span(selected[0].node);
  if (
    compilerExpression(caller.code.slice(callerRange.start, callerRange.end)) !==
    compilerExpression(sequenceVmNormalize)
  )
    throw new Error("changed sequence VM load/context/result call");
  const loaded = module.body
    .flatMap((statement) =>
      statement.type === "VariableDeclaration" && statement.kind === "const"
        ? statement.declarations
        : [],
    )
    .filter(
      (declaration) =>
        declaration.id.type === "Identifier" && declaration.id.value === "SEQUENCE_FIXES",
    );
  const binding = loaded[0];
  if (
    loaded.length !== 1 ||
    !binding?.init ||
    compilerExpression(
      caller.code.slice(
        span(astObject.parse(binding.init)).start,
        span(astObject.parse(binding.init)).end,
      ),
    ) !== compilerExpression(sequenceVmLoaded)
  )
    throw new Error("changed sequence VM loaded JS path/encoding");
  const calls = browserAstNodes(selected[0].node).filter(
    ({ node }) => node.type === "CallExpression",
  );
  const callee = (name: string) =>
    calls.filter(({ node }) => astObject.parse(node.callee).value === name);
  const contexts = callee("createContext"),
    runs = callee("runInContext");
  if (contexts.length !== 1 || runs.length !== 2 || !contexts[0] || !runs[0] || !runs[1])
    throw new Error("changed sequence VM call inventory");
  const args = (node: Record<string, unknown>) =>
    z
      .array(astObject)
      .parse(node.arguments)
      .map((arg) => astObject.parse(arg.expression));
  const loadArgs = args(runs[0].node),
    lookupArgs = args(runs[1].node);
  const literal = lookupArgs[0];
  if (literal?.type !== "StringLiteral" || literal.value !== sequenceVmSymbol)
    throw new Error("changed sequence VM lookup literal");
  const literalSpan = span(literal);
  if (caller.code.slice(literalSpan.start, literalSpan.end) !== JSON.stringify(sequenceVmSymbol))
    throw new Error("escaped sequence VM lookup literal");
  const reads = browserAstNodes(binding.init)
    .map(({ node }) => node)
    .filter(
      (node) =>
        node.type === "CallExpression" && astObject.parse(node.callee).value === "readFileSync",
    )
    .sort((a, b) => span(a).start - span(b).start);
  if (reads.length !== sequenceSources.length)
    throw new Error("incomplete sequence VM source binding");
  const at = (node: unknown) => span(astObject.parse(node)).start;
  return {
    pins: sequenceVmPaths.map((sourcePath) => ({
      sourcePath,
      sourceSha256: raw.get(sourcePath)?.sha256 ?? "",
    })),
    sourceBindingStart: at(binding.id),
    inputs: reads.map((call) => ({
      readFileStart: at(call.callee),
      urlConstructorStart: at(astObject.parse(args(call)[0]).callee),
    })),
    createContextStart: at(contexts[0].node.callee),
    loadCalleeStart: at(runs[0].node.callee),
    lookupCalleeStart: at(runs[1].node.callee),
    loadSourceStart: at(loadArgs[0]),
    loadContextStart: at(loadArgs[1]),
    lookupContextStart: at(lookupArgs[1]),
    literalSpan,
    callerRange,
  };
}
export function inspectSequenceVmPrograms(
  raw: ReadonlyMap<string, RawUnusedSource>,
): BrowserUnusedProgram[] {
  const owner = inspectSequenceVmOwner(raw);
  const programs = sequenceSources.map((sourcePath): BrowserUnusedProgram => {
    const source = raw.get(sourcePath);
    if (!source) throw new Error("missing sequence VM producer");
    return {
      sourcePath,
      sourceSha256: source.sha256,
      role: "vm-source",
      mode: "sequence-vm-test",
      start: 0,
      end: source.code.length,
      removals: [],
      data: null,
    };
  });
  return [
    ...programs,
    {
      sourcePath: sequenceVmPaths[1],
      sourceSha256: owner.pins[1]?.sourceSha256 ?? "",
      role: "vm-result-literal",
      mode: "sequence-vm-test",
      start: owner.literalSpan.start + 1,
      end: owner.literalSpan.end - 1,
      removals: [],
      data: null,
      consumerRoute: owner.pins,
      callerRange: {
        sourcePath: sequenceVmPaths[1],
        sourceSha256: owner.pins[1]?.sourceSha256 ?? "",
        ...owner.callerRange,
      },
    },
  ];
}

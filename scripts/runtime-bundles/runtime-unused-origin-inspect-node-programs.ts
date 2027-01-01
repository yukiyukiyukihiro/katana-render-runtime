import { createHash } from "node:crypto";
import { parseSync } from "@swc/core";
import {
  type BrowserUnusedProgram,
  browserAstNodes,
  nodeFunctionRoute,
  verifyNodeFunctionBinding,
} from "./runtime-unused-origin-browser-program";
import {
  compilerExpression,
  nodeFunctionConstructor,
  nodeFunctionLiveRoute,
  nodeFunctionReturn,
  nodeFunctionSelectedSpanSha256,
} from "./runtime-unused-origin-compiler-expression";
import {
  mapResourceRange,
  type NodeFunctionResource,
  type NodeFunctionSegment,
  type RawUnusedSource,
} from "./runtime-unused-origin-diagnostic-schema";

const bootstrapPrefix =
  "crates/katana-render-runtime/src/renderer/backends/html_runtime/bootstrap/";
export function assembleNodeFunctionResource(
  raw: ReadonlyMap<string, RawUnusedSource>,
): NodeFunctionResource {
  const manifest = raw.get(nodeFunctionRoute[1].sourcePath);
  if (
    !manifest ||
    manifest.code !==
      nodeFunctionRoute
        .slice(2)
        .map(({ sourcePath }) => sourcePath.slice(bootstrapPrefix.length))
        .join("\n") +
        "\n"
  )
    throw new Error("changed node Function bootstrap manifest");
  let assembled = "";
  const segments: NodeFunctionSegment[] = [];
  for (const [index, binding] of nodeFunctionRoute.slice(2).entries()) {
    const source = raw.get(binding.sourcePath);
    if (!source) throw new Error("missing node Function bootstrap source");
    const prefix = index === 7 ? "const __krrElementPrototype = {\n" : "";
    const suffix = index === 6 ? "};\n" : "";
    const part = source.code.slice(prefix.length, source.code.length - suffix.length);
    segments.push({
      sourcePath: binding.sourcePath,
      sourceSha256: source.sha256,
      sourceStart: prefix.length,
      assembledStart: assembled.length,
      assembledEnd: assembled.length + part.length,
    });
    assembled += part;
  }
  return { code: assembled, sha256: physicalHash(assembled), segments };
}
function physicalHash(code: string) {
  return createHash("sha256").update(Buffer.from(code)).digest("hex");
}
function verifyNodeFunctionResource(resource: NodeFunctionResource) {
  const expected = nodeFunctionRoute.slice(2);
  if (
    resource.segments.length !== expected.length ||
    resource.segments.some(
      (segment, index) =>
        segment.sourcePath !== expected[index]?.sourcePath ||
        segment.sourceSha256 !== expected[index]?.sourceSha256,
    )
  )
    throw new Error("changed node Function bootstrap resource route");
}

const nodeFunctionRegex = [
  /^const __krrInstallBodyLoadHandler = \(body, source\) => \{[\s\S]*?^\};/m,
  /^globalThis\.__krrInstallStaticBodyLoadHandler = \(parserSource, laterToken = false\) => \{[\s\S]*?^\};/m,
];
function nodeFunctionBodyPrograms(
  resource: NodeFunctionResource,
  inspected: ReturnType<typeof nodeFunctionConstructor>,
  consumerRoute: readonly { sourcePath: string; sourceSha256: string }[],
) {
  return nodeFunctionRegex.map((regex, index): BrowserUnusedProgram => {
    const selection = inspected.find(index === 0 ? "bodyLoadHandler" : "staticBodyLoadHandler");
    const literals = browserAstNodes(selection).filter(({ node }) => node.type === "RegExpLiteral");
    if (
      literals.length !== 1 ||
      literals[0]?.node.pattern !== regex.source ||
      literals[0]?.node.flags !== regex.flags
    )
      throw new Error("changed node Function regex selector");
    const match = regex.exec(resource.code);
    if (!match || resource.code.slice(match.index + match[0].length).match(regex))
      throw new Error("missing/ambiguous node Function body resource");
    if (
      createHash("sha256").update(match[0]).digest("hex") !==
      nodeFunctionSelectedSpanSha256[index + 1]
    )
      throw new Error("changed node Function selected resource body");
    parseSync(match[0], { syntax: "ecmascript" });
    const span = mapResourceRange(resource, match.index, match.index + match[0].length);
    return {
      sourcePath: span.sourcePath,
      sourceSha256: span.sourceSha256,
      mode: "node-function-test",
      role: "node-function-body",
      start: span.start,
      end: span.end,
      removals: [],
      data: null,
      consumerRoute,
    };
  });
}
export function inspectNodeFunctionPrograms(
  producer: RawUnusedSource,
  resource: NodeFunctionResource,
): BrowserUnusedProgram[] {
  verifyNodeFunctionResource(resource);
  verifyNodeFunctionBinding(producer, resource);
  const inspected = nodeFunctionConstructor(producer.code);
  const consumerRoute = nodeFunctionLiveRoute();
  const callerRange = inspected.span(inspected.caller.span);
  if (
    createHash("sha256")
      .update(producer.code.slice(callerRange.start, callerRange.end))
      .digest("hex") !== nodeFunctionSelectedSpanSha256[0]
  )
    throw new Error("changed node Function selected caller");
  const ranges = inspected.strings.map((argument) => inspected.span(argument.span));
  const first = ranges[0],
    last = ranges.at(-1),
    tail = inspected.template.quasis.at(-1);
  if (!first || !last || !tail || tail.raw !== `\\n${nodeFunctionReturn}`)
    throw new Error("unknown node Function source ranges");
  const callerSourceRange = {
    sourcePath: nodeFunctionRoute[0].sourcePath,
    sourceSha256: producer.sha256,
    ...callerRange,
  };
  const callAstSha256 = createHash("sha256")
    .update(compilerExpression(producer.code.slice(callerRange.start, callerRange.end)))
    .digest("hex");
  const common = {
    callerRange: callerSourceRange,
    callAstSha256,
    sourcePath: nodeFunctionRoute[0].sourcePath,
    sourceSha256: producer.sha256,
    mode: "node-function-test" as const,
    data: null,
    consumerRoute,
  };
  return nodeFunctionSelectedPrograms(resource, inspected, ranges, first, last, tail, common);
}
function nodeFunctionSelectedPrograms(
  resource: NodeFunctionResource,
  inspected: ReturnType<typeof nodeFunctionConstructor>,
  ranges: readonly { start: number; end: number }[],
  first: { start: number; end: number },
  last: { start: number; end: number },
  tail: { span: unknown },
  common: Omit<BrowserUnusedProgram, "role" | "start" | "end" | "removals"> &
    Required<Pick<BrowserUnusedProgram, "callerRange" | "callAstSha256" | "consumerRoute">>,
): BrowserUnusedProgram[] {
  const tailSpan = inspected.span(tail.span);
  return [
    {
      ...common,
      role: "node-function-parameters",
      start: first.start,
      end: last.end,
      removals: ranges.flatMap((range) => [
        { start: range.start, end: range.start + 1 },
        { start: range.end - 1, end: range.end },
      ]),
    },
    ...nodeFunctionBodyPrograms(resource, inspected, common.consumerRoute).map((program) => ({
      ...program,
      callerRange: common.callerRange,
      callAstSha256: common.callAstSha256,
    })),
    {
      ...common,
      role: "node-function-return",
      start: tailSpan.start + 2,
      end: tailSpan.end,
      removals: [],
    },
  ];
}

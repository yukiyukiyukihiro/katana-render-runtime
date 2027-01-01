import {
  BrowserUnusedOrigin,
  inspectNodeFunctionPrograms,
  inspectSequenceVmPrograms,
  inspectSharedSvgCaptureProgram,
  nodeFunctionRoute,
  nodeFunctionRuntimeAst,
  type RawUnusedSource,
  sequenceVmPaths,
  sharedSvgCaptureRoute,
  verifyNodeFunctionRoute,
} from "./runtime-unused-origin";
import { assembleNodeFunctionResource } from "./runtime-unused-origin-inspect-node-programs";
import { browserLintProjection } from "./unused-browser-projection";
import { type RuntimeUnusedContext, readUnusedPhysicalSource } from "./unused-physical-source";

export function nodeFunctionUnusedContext(
  root: string,
  raw: Map<string, RawUnusedSource>,
): RuntimeUnusedContext {
  const sources = nodeFunctionRoute.map((binding) => {
    const source = readUnusedPhysicalSource(root, binding.sourcePath);
    raw.set(binding.sourcePath, source);
    return source;
  });
  const producer = sources[0];
  if (!producer) throw new Error("missing node Function physical sources");
  verifyNodeFunctionRoute(raw);
  const resource = assembleNodeFunctionResource(raw);
  const programs = inspectNodeFunctionPrograms(producer, resource);
  const { code, map } = browserLintProjection(programs, raw, "node-function");
  const runtimeAstSha256 = nodeFunctionRuntimeAst(programs, raw, code);
  const bound = programs.map((program) => ({ ...program, runtimeAstSha256 }));
  return {
    name: "node-function-static-load-test",
    stages: ["assembled"],
    programs: bound,
    origin: new BrowserUnusedOrigin(code, map, bound, raw, "node-function"),
    codeBytesEqual: false,
  };
}

export function sharedSvgCaptureUnusedContext(
  root: string,
  raw: Map<string, RawUnusedSource>,
): RuntimeUnusedContext {
  for (const binding of sharedSvgCaptureRoute)
    raw.set(binding.sourcePath, readUnusedPhysicalSource(root, binding.sourcePath));
  const programs = [inspectSharedSvgCaptureProgram(raw)];
  const { code, map } = browserLintProjection(programs, raw, "shared-svg-capture");
  return {
    name: "shared-svg-capture-sizing",
    stages: ["assembled"],
    programs,
    codeBytesEqual: false,
    origin: new BrowserUnusedOrigin(code, map, programs, raw, "shared-svg-capture"),
  };
}

export function sequenceVmUnusedContext(
  root: string,
  raw = new Map<string, RawUnusedSource>(),
): RuntimeUnusedContext {
  for (const sourcePath of sequenceVmPaths)
    raw.set(sourcePath, readUnusedPhysicalSource(root, sourcePath));
  const programs = inspectSequenceVmPrograms(raw);
  const { code, map } = browserLintProjection(programs, raw, "sequence-vm-test");
  return {
    name: "sequence-vm-test",
    stages: ["assembled"],
    programs,
    codeBytesEqual: false,
    origin: new BrowserUnusedOrigin(code, map, programs, raw, "sequence-vm-test"),
  };
}

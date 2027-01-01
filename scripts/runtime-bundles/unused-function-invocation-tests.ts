import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { unusedProgramMetadata } from "./runtime-unused-check";
import { nodeFunctionUnusedContext, verifyUnusedSources } from "./runtime-unused-contexts";
import {
  functionContext,
  functionOrigin,
  functionRaw,
  functionRoot,
  functionRoute,
} from "./unused-function-fixture";
import { diagnosticAt } from "./unused-source-fixture";

export function unusedFunctionInvocationTests(): void {
  test("actual node Function constructor preserves parameter/body/return spans and real caller metadata", () => {
    expect(functionOrigin.programs.map((program) => program.role)).toEqual([
      "node-function-parameters",
      "node-function-body",
      "node-function-body",
      "node-function-return",
    ]);
    expect(functionContext.codeBytesEqual).toBe(false);
    const metadata = unusedProgramMetadata(functionContext.name, functionOrigin.programs);
    expect(metadata.realm).toBe("Node/Bun unit new Function, installStaticLoadHandler constructor");
    expect("fullSourceClosure" in metadata && metadata.fullSourceClosure).toBe(false);
    expect("executionVerified" in metadata && metadata.executionVerified).toBe(false);
    for (const program of functionOrigin.programs) {
      expect(program.mode).toBe("node-function-test");
      expect(program.runtimeAstSha256).toMatch(/^[a-f0-9]{64}$/);
      expect(program.callAstSha256).toMatch(/^[a-f0-9]{64}$/);
      expect(program.callerRange?.sourcePath).toBe(functionRoute[0] ?? "");
      expect(program.callerRange?.sourceSha256).toBe(
        functionRaw.get(functionRoute[0] ?? "")?.sha256,
      );
      expect(program.consumerRoute).toHaveLength(functionRoute.length);
    }
    verifyUnusedSources(functionRoot, functionRaw);
  });

  test.each(functionRoute)(
    "node Function rejects unrelated suffix changes in pinned input %s",
    (name) => {
      const file = path.join(functionRoot, name);
      const before = fs.readFileSync(file);
      try {
        fs.writeFileSync(file, Buffer.concat([before, Buffer.from("\n// unrelated suffix\n")]));
        expect(() => nodeFunctionUnusedContext(functionRoot, new Map())).toThrow();
      } finally {
        fs.writeFileSync(file, before);
      }
    },
  );

  test.each(["parameter", "body", "return"])("node Function maps actual %s source span", (site) => {
    const marker =
      site === "parameter"
        ? "__krrStoreEventHandler"
        : site === "body"
          ? "__krrInstallBodyLoadHandler"
          : "__krrInstallStaticBodyLoadHandler";
    const code = functionOrigin.assembled;
    const start = site === "return" ? code.lastIndexOf(marker) : code.indexOf(marker);
    const origin = functionOrigin.resolve(diagnosticAt(code, start, marker.length), "assembled");
    expect(origin.sourcePath).toBe(
      site === "body" ? (functionOrigin.programs[1]?.sourcePath ?? "") : (functionRoute[0] ?? ""),
    );
    expect(functionRaw.get(origin.sourcePath)?.code.slice(origin.start, origin.end)).toBe(marker);
    expect(() =>
      functionOrigin.resolve(diagnosticAt(code, start, marker.length), "normalized"),
    ).toThrow();
  });
}

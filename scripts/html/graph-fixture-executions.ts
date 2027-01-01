import { parseSync, version as swcVersion } from "@swc/core";
import { astNodes } from "./graph-ast-nodes";
import { functionNamed } from "./graph-ast-syntax";
import {
  type ExternalToolBinding,
  type ExternalToolRequest,
  object,
  type SourceCodeContext,
} from "./graph-foundation";
import {
  canonicalNativeUnitAstDigest,
  NATIVE_UNIT_PROGRAM,
  sourceDigest,
} from "./graph-native-unit";
import { type ProcessBinding, processMethod } from "./graph-shell-process";

export const DUPLICATION_CLI_FIXTURE = {
  caller: "scripts/quality/duplication-check-fixture-cli.ts",
  sources: [
    "scripts/quality/duplication-check.ts",
    "scripts/quality/duplication-check-inventory-report.ts",
    "scripts/quality/duplication-check-run-jscpd.ts",
    "scripts/quality/duplication-check-statistics.ts",
    "scripts/quality/duplication-check-unapproved-clones.ts",
    "scripts/quality/duplication-check-verified-third-party-javascript.ts",
    "scripts/quality/duplication-schema.ts",
    "scripts/quality/owned-source-inventory.ts",
    "scripts/drawio/resource-common.ts",
    "scripts/drawio/resource-image-validation.ts",
  ],
  moduleAstSha256: "cc3122a27d595c6e7cf9ac6e5c222dcbd5f0e2807a9d7a36e1816e57bec95fa2",
};

export function duplicationFixtureExecutions(
  module: Record<string, unknown>,
  context: SourceCodeContext | undefined,
): { calls: Map<Record<string, unknown>, string[]>; errors: string[] } {
  const result = new Map<Record<string, unknown>, string[]>();
  if (context?.name !== DUPLICATION_CLI_FIXTURE.caller) return { calls: result, errors: [] };
  if (DUPLICATION_CLI_FIXTURE.sources.some((source) => context.read(source) === undefined))
    return { calls: result, errors: ["!unresolved-executable"] };
  const fixture = functionNamed(module, "withDuplicationCliFixture");
  const runner = functionNamed(module, "runDuplicationCli");
  if (
    !fixture ||
    !runner ||
    canonicalNativeUnitAstDigest(module) !== DUPLICATION_CLI_FIXTURE.moduleAstSha256
  )
    return { calls: result, errors: ["!unresolved-executable"] };
  const calls = astNodes(runner).filter((node) => {
    const callee = object(node.callee);
    return (
      node.type === "CallExpression" &&
      callee?.type === "MemberExpression" &&
      object(callee.object)?.value === "Bun" &&
      object(callee.property)?.value === "spawnSync"
    );
  });
  if (calls.length === 1 && calls[0]) result.set(calls[0], ["!execute-local:duplication-check.ts"]);
  return {
    calls: result,
    errors: result.size === 1 ? [] : ["!unresolved-executable"],
  };
}

// CLI の引数解決から PNG 出力までを同じ呼び出し経路として確認する。
const DRAWIO_CLI_SOURCES = {
  "main.rs": "2912ee3ce781f3f562d10c3a8988741b0d10c57fa259aee8bb7eae3e9e0c5a17",
  "commands.rs": "05914f7114509dde1efc138a3eb0ab625c39213a613717bcf241dbd175faa3ad",
  "diagram_cmd.rs": "d67773372f36ec1a60178c8b96c16a2bab39690ef49fd5f2a96dfeb3cc642d71",
  "rasterize.rs": "10d7855341505b9905df31755c433c6bd7b21196b05fc8b8ebdcc3e450e8087f",
} as const;

export function drawioCandidateExecutions(
  module: Record<string, unknown>,
  source: string,
  context: SourceCodeContext | undefined,
  processes: Map<string, ProcessBinding>,
): Map<Record<string, unknown>, string[]> {
  const result = new Map<Record<string, unknown>, string[]>();
  if (
    context?.name !== "scripts/drawio/candidate-svg-rasterize.ts" ||
    sourceDigest(source) !== "1f5656e1851acaeb54e000943ea2895e5f70873362aa3cedb782f49f07ee86f3"
  )
    return result;
  const directory = "crates/katana-render-runtime-cli/src";
  for (const [file, reviewed] of Object.entries(DRAWIO_CLI_SOURCES)) {
    const input = context.read(`${directory}/${file}`);
    if (input === undefined || sourceDigest(input) !== reviewed) return result;
  }
  const entrypoint = `${directory}/main.rs`;
  const calls = astNodes(module).filter((node) => {
    if (node.type !== "CallExpression") return false;
    const process = processMethod(object(node.callee), processes);
    return process?.api === "node" && process.method === "spawnSync";
  });
  if (calls.length === 1 && calls[0]) result.set(calls[0], [entrypoint]);
  return result;
}

export function externalToolBindingMatches(
  request: ExternalToolRequest,
  binding: ExternalToolBinding,
): boolean {
  return (
    Object.entries(request).every(([key, value]) => Reflect.get(binding, key) === value) &&
    binding.packageName === "typescript" &&
    binding.packageVersion === "7.1.2" &&
    binding.verification === "observed-local-pins" &&
    binding.artifactVerified === false &&
    binding.inputPins.length > 0 &&
    binding.inputPins.every(
      (pin) => pin.physicalPath.length > 0 && /^[a-f0-9]{64}$/.test(pin.sha256),
    ) &&
    binding.runtime.kind === "bun" &&
    binding.runtime.version === "1.4.5" &&
    binding.runtime.path.length > 0 &&
    /^[a-f0-9]{64}$/.test(binding.runtime.sha256) &&
    binding.lockIdentities.length > 0 &&
    binding.lockIdentities.every(
      (identity) => identity.defaultRegistry && identity.integrity.startsWith("sha512-"),
    )
  );
}

export function nativeUnitProgramVerified(
  module: Record<string, unknown>,
  source: string,
  context: SourceCodeContext,
): boolean {
  if (!reviewedUnitSourceMatches(source, module, NATIVE_UNIT_PROGRAM, "wrapper")) return false;
  const caller = context.importerSource;
  if (
    caller === undefined ||
    caller !== context.read(NATIVE_UNIT_PROGRAM.caller) ||
    !reviewedUnitSourceMatches(caller, undefined, NATIVE_UNIT_PROGRAM, "caller")
  )
    return false;
  return true;
}

export function reviewedUnitSourceMatches(
  source: string,
  module: unknown,
  program: {
    wrapperSourceSha256: string;
    wrapperAstSha256: string;
    callerSourceSha256: string;
    callerAstSha256: string;
    swcVersion: string;
  },
  role: "wrapper" | "caller",
): boolean {
  const expectedSource =
    role === "wrapper" ? program.wrapperSourceSha256 : program.callerSourceSha256;
  const expectedAst = role === "wrapper" ? program.wrapperAstSha256 : program.callerAstSha256;
  if (sourceDigest(source) !== expectedSource || swcVersion !== program.swcVersion) return false;
  try {
    const ast = module ?? parseSync(source, { syntax: "typescript", tsx: true });
    return canonicalNativeUnitAstDigest(ast) === expectedAst;
  } catch {
    return false;
  }
}

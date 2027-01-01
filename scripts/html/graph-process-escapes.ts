import { parseSync, version as swcVersion } from "@swc/core";
import { astNodes } from "./graph-ast-nodes";
import { importKey, memberOf } from "./graph-ast-syntax-helpers";
import { NATIVE_WIDTH_HASH_CALLER } from "./graph-facts-policy";
import { externalToolBindingMatches } from "./graph-fixture-executions";
import {
  type ExternalToolRequest,
  identifierKey,
  object,
  type SourceCodeContext,
} from "./graph-foundation";
import {
  canonicalNativeUnitAstDigest,
  REVIEWED_SWC_VERSION,
  sourceDigest,
} from "./graph-native-unit";
import {
  bunNamespaceEscaped,
  bunSpyArgument,
  directCallOf,
  globalBunReference,
  isTypeofReference,
  nodeProcessEscaped,
} from "./graph-process-routes";
import { type ProcessBinding, processMethod, processMethods } from "./graph-shell-process";
import { assignedBindings } from "./graph-static-bindings";

export function reviewedBunSpyArguments(module: Record<string, unknown>): Set<object> {
  const spyOn = importKey(module, "bun:test", "spyOn");
  const allowed = new Set<object>();
  if (!spyOn) return allowed;
  const assigned = assignedBindings(module);
  if (assigned.has(spyOn) || assigned.has("Bun:1")) return allowed;
  const nodes = astNodes(module);
  const restores = new Set(
    nodes
      .filter(
        (node) =>
          node.type === "CallExpression" &&
          memberOf(node.callee, identifierKey(object(node.callee)?.object), "mockRestore") &&
          Array.isArray(node.arguments) &&
          node.arguments.length === 0,
      )
      .map((node) => object(object(node.callee)?.object)),
  );
  const declarations = nodes
    .filter((node) => node.type === "VariableDeclaration" && node.kind === "const")
    .flatMap((node) => (Array.isArray(node.declarations) ? node.declarations : []));
  for (const value of declarations) {
    const variable = object(value);
    const candidate = bunSpyArgument(variable, spyOn, assigned);
    if (!candidate) continue;
    const uses = nodes.filter((node) => identifierKey(node) === candidate.key);
    if (uses.length === 2 && uses.every((node) => node === variable?.id || restores.has(node)))
      allowed.add(candidate.target);
  }
  return allowed;
}

export function processApiEscaped(
  node: Record<string, unknown>,
  parent: Record<string, unknown> | undefined,
  grandparent: Record<string, unknown> | undefined,
  processes: Map<string, ProcessBinding>,
): boolean {
  if (bunNamespaceEscaped(node, parent, processes)) return true;
  if (globalBunReference(node)) return !isTypeofReference(node, parent);
  const binding = processes.get(identifierKey(node) ?? "");
  if (binding && (binding.api === "node" || processMethods.includes(binding.method)))
    return nodeProcessEscaped(node, parent, grandparent, binding, processes);
  return bunMemberEscaped(node, parent, processes);
}

export function bunMemberEscaped(
  node: Record<string, unknown>,
  parent: Record<string, unknown> | undefined,
  processes: Map<string, ProcessBinding>,
): boolean {
  if (node.type !== "MemberExpression") return false;
  const method = processMethod(node, processes);
  const key = identifierKey(node.object);
  const namespace = processes.get(key ?? "");
  const computed = object(node.property)?.type === "Computed";
  const bunNamespace = key === "Bun:1" || (namespace?.api === "bun" && namespace.method === "*");
  if (method?.api !== "bun" && !(computed && bunNamespace)) return false;
  return (
    (computed || processMethods.includes(method?.method ?? "")) &&
    !(directCallOf(node, parent) && !computed)
  );
}

export function bindExternalCall(
  node: Record<string, unknown>,
  toolCall: Record<string, unknown> | undefined,
  module: Record<string, unknown>,
  source: string,
  context: SourceCodeContext | undefined,
): boolean {
  if (node !== toolCall || !context?.resolveExternalTool || !context.onExternalToolBinding)
    return false;
  const request: ExternalToolRequest = {
    kind: "typescript-bootstrap",
    caller: context.name,
    target: "node_modules/typescript/bin/tsc",
    executable: "process.execPath",
    argvClass: "typescript-show-config-safe-project",
    callerSourceSha256: sourceDigest(source),
    callerAstSha256: canonicalNativeUnitAstDigest(module),
    swcVersion,
  };
  try {
    const binding = context.resolveExternalTool(request);
    if (!binding || !externalToolBindingMatches(request, binding)) return false;
    context.onExternalToolBinding(binding);
    return true;
  } catch {
    return false;
  }
}

export const HOST_EVIDENCE_SOURCE_AST_SHA256: Record<string, string | readonly string[]> = {
  "scripts/runtime-bundles/runtime-rust-facts-host-freshness-cases-process-platform-win32-just.ts":
    "0fede421a1a393843206c4270fde4be0015fe4115334135b1c75ff8959e29670",
  "scripts/runtime-bundles/runtime-rust-facts-host-freshness-cases-symlink-hardlink-copy-system.ts":
    "d07fb21e4eabeca77f5780f451549be7ac9ee9869beaced6b68ba5445ddd9c99",
  "scripts/runtime-bundles/runtime-rust-facts-host-freshness-fixture-tool-proxy.ts":
    "c2ee44b5cc4f67e837d0565c046c87a0327391d92f50ea5e7a0a4c5d1a0dbcc5",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-diagnostic-configuration.ts":
    "5fd7a2644372551ca77f5c12e56f786b894bb54e2e921240631671e0fcebf14b",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-inputs-math-jax-tool-record.ts":
    "e7731b90dcd8fc4267d0713c5f55ba21224ce8e53f3de630a2696b16d6e8009b",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-cases-map-source-map-asset.ts":
    "54a7c16190135ddfcb244961424c191540d8b568ca8e2429fde76b29001600c9",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-cases-math-jax-executable-pins.ts":
    "b718dcd72dcbf2fc949b0025c7081a34931866f54775c8637db7f9d48a78ea74",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-fixture-current-receipt.ts":
    "133820cd4cb35d4951aa9d77bfed73ca934c1c23640262f475e6bfb0ec728440",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-fixture-mutations.ts":
    "18efd5e68504534d56f63c7181453a72c8ff5e9cbca3249d8161cb310a6dda00",
  "scripts/runtime-bundles/runtime-rust-facts-host-input-differences.ts":
    "de652fc83813cdbe5e729eedc56406a943ebf00f1eb6ff55452a96e2d6600b21",
  "scripts/runtime-bundles/runtime-rust-facts-host-fingerprint.ts":
    "9ac963834f933ca182d1c2838b009728b86b9d557efdd185f0bdc49914fb1a20",
  "scripts/runtime-bundles/runtime-rust-facts-host-protocol-inputs-schema.ts":
    "4f68d10834f224ce393bb334a850a3398534c237eb38bb2e9101fe07c5f1b84a",
  "scripts/runtime-bundles/runtime-rust-facts-host-protocol-artifact-path.ts":
    "550400a0da51bd51764f30a73a6acebfeebff931c939dcb0debb7543f453eee6",
  "scripts/runtime-bundles/runtime-rust-facts-host-protocol-publish-binary.ts":
    "fed70b8678ec05eae822e8f55f8ec5875075477d7df039f56f1d8e6fea3e9036",
  "scripts/runtime-bundles/runtime-rust-facts-host-prepare.ts":
    "87190820c059adf06c07bca02ff26d1faf1df7cdb90fdfa7bae3a139d19dad78",
  "scripts/runtime-bundles/runtime-unused-native-width-hash.ts":
    "fc7a4287a12ac61d4942a7a81e752b0b9cb1a81e158198b18dd78781a3b4fc65",
  "scripts/runtime-bundles/runtime-rust-facts-host.ts":
    "360927cbf52b32790bf0a943521e9e305b7ce151489242ccac07c356bf5dae64",
  "scripts/runtime-bundles/runtime-rust-facts-host-inputs.ts":
    "d2899d4eef465b456eef347d42d249cd49e149ae3ac037891ee27226afc45c64",
  "scripts/runtime-bundles/runtime-rust-facts-host-metadata.ts":
    "487d4cedf7cf10a522f10a4a1a5935dbf29b749b0cb8d13e0488565d7e001d4c",
  "scripts/runtime-bundles/pre-split-mathjax-facts.ts":
    "1dba40f1679abf5cf5b210b665471e360feec8b50b36166343e64741b7af62fa",
  "scripts/runtime-bundles/runtime-rust-facts-host-protocol.ts":
    "20b7cfe766eaa9ecbe42224ecb26a553048ff51ee231667f8a7856d66372823a",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence.ts":
    "bcf09bc8c510e2e4ea6aa4bfc940c133aa47e576c1520e3a1955714b0f11fa83",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-inputs.ts":
    "f11197df99ebacbda5fc38811ba92926daa3951530a68a862d71b4b2c9164d27",
  "scripts/runtime-bundles/runtime-unused-import-scan.ts":
    "fb40e604fd7b9063f066fd70f5029fec5210eac638a2f74b8777279a4d2c55c8",
  "scripts/runtime-bundles/runtime-mathjax-audit-evidence-producer.ts":
    "7ebce6df5e2534548bc16efb72981e9af2f1f458ac6ec67109c5dccbbe8c05a2",
};

export function hostEvidenceSourceVerified(name: string, source: string): boolean {
  const expected = HOST_EVIDENCE_SOURCE_AST_SHA256[name];
  if (!expected || swcVersion !== REVIEWED_SWC_VERSION) return false;
  try {
    const ast = parseSync(source, { syntax: "typescript", tsx: false });
    const digest = canonicalNativeUnitAstDigest(ast, [], name === NATIVE_WIDTH_HASH_CALLER);
    return typeof expected === "string" ? digest === expected : expected.includes(digest);
  } catch {
    return false;
  }
}

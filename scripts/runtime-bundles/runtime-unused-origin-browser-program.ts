import { parseSync } from "@swc/core";
import { z } from "zod";
import type { RawUnusedSource } from "./runtime-unused-origin-diagnostic-schema";
import { physicalUnusedSource } from "./runtime-unused-origin-physical-source";
export interface BrowserUnusedProgram {
  readonly sourcePath: string;
  readonly sourceSha256: string;
  readonly role:
    | "provider"
    | "callback"
    | "native-test-trace"
    | "rust-result-literal"
    | "node-function-parameters"
    | "node-function-body"
    | "node-function-return"
    | "vm-source"
    | "vm-result-literal";
  readonly mode:
    | "owned-reference"
    | "both"
    | "strictVendorOriginal"
    | "rust-native-test"
    | "node-function-test"
    | "shared-svg-capture"
    | "sequence-vm-test";
  readonly start: number;
  readonly end: number;
  readonly removals: readonly { start: number; end: number }[];
  readonly data: string | null;
  readonly runtimeAstSha256?: string;
  readonly callAstSha256?: string;
  readonly consumerRoute?: readonly { sourcePath: string; sourceSha256: string }[];
  readonly captureCallers?: readonly {
    sourcePath: string;
    sourceSha256: string;
    start: number;
    end: number;
    callAstSha256: string;
    mode: "officialFallback" | "strictViewBox";
    strictSource: string;
  }[];
  readonly callerRange?: { sourcePath: string; sourceSha256: string; start: number; end: number };
}
const nodeFunctionBase = "crates/katana-render-runtime/src/renderer/backends/html_runtime/";
const nodeFunctionBootstrapPins = [
  ["01-native-mutations.js", "1d6b46c42aef9d40b50a78ea7ac264fb50e47a9e4f92cc6927239ce925210068"],
  ["02-timers-and-web-apis.js", "e7cb50e69839f293af44ecb2e326d9419e6de52a1678f8ed9bad9695c3059f43"],
  ["03-event-listeners.js", "10ca0c760691a3c351fe6de79da88701342709758eaafdd01486ee1887ae1e3c"],
  ["04-event-target.js", "aad7714088391fa0cc4b49792a35a61390faf5a20d68f4a299db97b72ac9103c"],
  ["05-element-identity.js", "dcd47b523f5baf08ab8719a8e0d23ddb07ca1adb3d1c112218c96228ef6503e1"],
  ["06-live-children.js", "9a8eac02da7469a710047a2de1ff1a5f50dc5e5ff261c5ca0a2e59ad5cb2d851"],
  ["07-element-properties.js", "1ee28dbc8bb395041a4e91cbe08f873dcf17485c2fdf7cff8420af2a0519321e"],
  ["08-element-methods.js", "a8a1f61aa33621f3f5b3399fa1cbbe260a002ef02a102501a1acef9d1d239e23"],
  ["09-event-propagation.js", "ece0d5f134e51e7118b05d27d19c575a1d29bade0c0a2b459d7b56fb20e64c45"],
  ["10-mutation-observer.js", "3202e1f41cda4c1075f2129646f5d9341878ab29070964e89ba455798b98ef8a"],
  ["11-document.js", "99d27d923a4c10364ee50beeba093a317972cbed5a0ec948f1cda467442e1600"],
  ["12-intersection-bounds.js", "b3c8db1c8fbc2c87c18bda0d43e49eeabfe8c59c3b99a61e517f6e34e9c18b9d"],
  [
    "13-polygon-intersection.js",
    "cfcd4d6674c5189f528ef3a244527edbb00143be4b561eefe0651e2eb2bf4255",
  ],
  ["14-rounded-clips.js", "0623022ff51dba54f695228d993aa5b272591a421b36792820d3d98bc27c0cde"],
  ["15-root-bounds.js", "3af70726bb5f9d2a733c3f5e787f53a96320284478b5252095c7e386ff6d5f4f"],
  ["16-intersection-entry.js", "4c12c200784efba8848af15e5dae18fe80e6dbae0e5634a12bca7c95bc319770"],
  ["17-observers.js", "64674167e7fd35b16d58392c3add1f992a05360da2b4bc6392ded61bc42333a0"],
  ["18-ready-state.js", "a083b9fa02c4c43eba1dc5584ced165cee109f5ce0e3f01f6b09a453c05a9c20"],
  ["19-image-payload.js", "84954dbe551c732dbbf27a0ee935b348c995cc412a1ccb3e62707df50e27f72c"],
  ["20-jpeg-markers.js", "96b8c1ae3ce69b5603eee1a8cbe5575dfd688e85930da5a6206ce8d2277058e5"],
  ["21-jpeg-scans.js", "409d5a4a404928b576cf24272afe43bf927e04c788cba699457c5f51336cfb63"],
  ["22-gif.js", "ecb96e29fb39e0574c547aab5d9e1b64462a1189f719b153fb4c9e2bb5ce26ba"],
  ["23-image-decoding.js", "5a9f35a492b5008670e8c89d1365ebff26c1bd6959215dffa9237c781a764cbf"],
  ["24-load-events.js", "4cc8a6db179850c96a06b04d98822a25b50930db4962cf0feb1a6a3ef405a41e"],
] as const;
export const nodeFunctionRoute = [
  {
    sourcePath: `${nodeFunctionBase}dom_bootstrap_test.js`,
    sourceSha256: "1608a71b53b5881b6ed6c2bc93f7fef63a832adfa740564a16a855bef1cfba1d",
  },
  {
    sourcePath: `${nodeFunctionBase}bootstrap/sources.list`,
    sourceSha256: "0911eb0dfec04d4943549f95e88a54575a332f7b570a02846b67653c724c92b2",
  },
  ...nodeFunctionBootstrapPins.map(([name, sourceSha256]) => ({
    sourcePath: `${nodeFunctionBase}bootstrap/${name}`,
    sourceSha256,
  })),
] as const;
export function verifyNodeFunctionBinding(producer: RawUnusedSource, resource: RawUnusedSource) {
  if (
    physicalUnusedSource(Buffer.from(producer.code)).sha256 !== producer.sha256 ||
    physicalUnusedSource(Buffer.from(resource.code)).sha256 !== resource.sha256
  )
    throw new Error("changed node Function consumer/resource");
}
export function nodeFunctionDeclarations(code: string) {
  const module = parseSync(code, { syntax: "ecmascript" });
  const declarations = module.body.flatMap((statement) =>
    statement.type === "VariableDeclaration" && statement.kind === "const"
      ? statement.declarations
      : [],
  );
  const find = (name: string) => {
    const found = declarations.filter(
      (declaration) => declaration.id.type === "Identifier" && declaration.id.value === name,
    );
    if (found.length !== 1 || !found[0]?.init)
      throw new Error("missing/ambiguous node Function binding");
    return found[0].init;
  };
  return { module, find };
}
export const astObject = z.record(z.string(), z.unknown());
export const astSpan = z.object({
  start: z.number().int().positive(),
  end: z.number().int().positive(),
});
export function browserAstNodes(
  value: unknown,
  method = "",
  owner: Record<string, unknown> | null = null,
  includeFunctions = false,
): { node: Record<string, unknown>; method: string; owner: Record<string, unknown> | null }[] {
  if (Array.isArray(value))
    return value.flatMap((child) => browserAstNodes(child, method, owner, includeFunctions));
  const parsed = astObject.safeParse(value);
  if (!parsed.success) return [];
  const node = parsed.data;
  if (includeFunctions && node.type === "FunctionDeclaration") {
    owner = node;
    const id = astObject.parse(node.identifier);
    method = id.type === "Identifier" && typeof id.value === "string" ? id.value : "";
  } else if (node.type === "ClassMethod" || node.type === "MethodProperty") {
    owner = node;
    const key = astObject.parse(node.key);
    method = key.type === "Identifier" && typeof key.value === "string" ? key.value : "";
  }
  return [
    { node, method, owner },
    ...Object.entries(node)
      .filter(([key]) => key !== "span")
      .flatMap(([, child]) => browserAstNodes(child, method, owner, includeFunctions)),
  ];
}
export function nodeFunctionSpan(code: string, start: number, span: unknown) {
  const range = astSpan.parse(span);
  const bytes = Buffer.from(code);
  const offset = (at: number) =>
    new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(0, at - start)).length;
  return { start: offset(range.start), end: offset(range.end) };
}

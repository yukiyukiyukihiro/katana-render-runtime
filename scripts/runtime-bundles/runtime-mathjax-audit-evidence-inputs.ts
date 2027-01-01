import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import { canonicalRegularFile, type FileRecord } from "../mermaid/native-build-receipt";
import {
  mathJaxInputTree,
  mathJaxToolRecord,
  owned,
  record,
  resolveMathJaxToolDependency,
  runtimeUnusedImportInputs,
  unicode,
  verifyRuntimeUnusedImportPins,
} from "./runtime-mathjax-audit-evidence-inputs-math-jax-tool-record";
import { MATHJAX_SOURCE_PATH } from "./runtime-unused-mathjax";

export {
  environment,
  mathJaxToolRecord,
  owned,
  record,
  runtimeUnusedImportInputs,
  source,
  suffix,
  unicode,
  verifyRuntimeUnusedImportPins,
} from "./runtime-mathjax-audit-evidence-inputs-math-jax-tool-record";
export function inputs(root: string): FileRecord[] {
  if (
    process.env.BIOME_BINARY ||
    process.env.SWC_BINARY_PATH ||
    process.env.NODE_OPTIONS ||
    process.env.NODE_PATH
  )
    throw new Error("MathJax evidence rejects unpinned tool override");
  const imported = runtimeUnusedImportInputs(root);
  const files = [
    "package.json",
    "bun.lock",
    "biome.json",
    "tsconfig.json",
    "node_modules/@mathjax/src/package.json",
    "node_modules/@mathjax/mathjax-newcm-font/package.json",
    MATHJAX_SOURCE_PATH,
    "scripts/mermaid/native-build-receipt.ts",
    "scripts/mermaid/mermaid-pair-manifest.ts",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/mathjax/runtime_definition.ts",
    "crates/katana-render-runtime/src/markdown/diagram_runtime/source/shared/runtime_bundle.ts",
  ].map((name) => path.join(root, name));
  files.push(...imported.sources, ...imported.dedicatedTools);
  const trees = [
    "scripts/runtime-bundles",
    "node_modules/@mathjax/src/mjs",
    "node_modules/@mathjax/mathjax-newcm-font/mjs",
    "node_modules/@rollup",
    "node_modules/@swc",
    "node_modules/@biomejs",
    ..."rollup terser zod acorn acorn-loose acorn-walk source-map-js magic-string estree-walker picomatch resolve is-core-module deepmerge commondir fdir p-map @jridgewell @types/resolve @types/estree is-reference is-module smob es-errors hasown function-bind path-parse supports-preserve-symlinks-flag commander source-map-support source-map buffer-from"
      .split(" ")
      .map((name) => `node_modules/${name}`),
  ];
  if (fs.existsSync(path.join(root, "node_modules/fsevents"))) trees.push("node_modules/fsevents");
  for (const tree of trees) files.push(...mathJaxInputTree(root, tree));
  const bunx = Bun.which("bunx");
  const node = Bun.which("node");
  if (!bunx || !node) throw new Error("MathJax evidence requires actual bunx/node");
  const tools = new Map(
    [process.execPath, bunx, node].map((lookup) => {
      const entry = mathJaxToolRecord(lookup);
      return [entry.path, entry];
    }),
  );
  for (const name of ["bunfig.toml", ".npmrc"])
    if (fs.existsSync(path.join(root, name))) files.push(path.join(root, name));
  const records = [...new Set([...files, ...tools.keys()])]
    .sort()
    .map((file) => tools.get(file) ?? record(file));
  verifyMathJaxToolDependencies(records);
  verifyRuntimeUnusedImportPins(imported, records);
  return records;
}
export function verifyMathJaxToolDependencies(records: FileRecord[]) {
  const pins = new Set(records.map((entry) => entry.path));
  for (const manifest of records.filter(
    (entry) =>
      /\/node_modules\/(?:@[^/]+\/)?[^/]+\/package\.json$/.test(
        entry.path.split(path.sep).join("/"),
      ) && !entry.path.includes(`${path.sep}@mathjax${path.sep}`),
  )) {
    const metadata = z
      .object({
        dependencies: z.record(z.string(), z.string()).optional(),
        optionalDependencies: z.record(z.string(), z.string()).optional(),
      })
      .parse(JSON.parse(fs.readFileSync(manifest.path, "utf8")));
    for (const [name, optional] of [
      ...Object.keys(metadata.dependencies ?? {}).map((name) => [name, false] as const),
      ...Object.keys(metadata.optionalDependencies ?? {}).map((name) => [name, true] as const),
    ]) {
      const resolved = resolveMathJaxToolDependency(manifest.path, name, optional);
      if (resolved === null) continue;
      if (!pins.has(canonicalRegularFile(resolved, "MathJax resolved dependency")))
        throw new Error(`MathJax tool dependency is absent from physical pins: ${name}`);
    }
  }
}
export function artifactNames() {
  return [
    "inspection.json",
    "owned-audit.json",
    "biome-context-probe.json",
    ...[owned, unicode].flatMap((name) =>
      ["js", "json", "stdout", "stderr"].map((extension) => `${name}.${extension}`),
    ),
  ].sort();
}
export function diagnosticArgv(root: string, directory: string, name: string) {
  if (fs.realpathSync(root) !== root) throw new Error("noncanonical MathJax evidence root");
  return [
    "bunx",
    "--no-install",
    "biome",
    "lint",
    `--config-path=${path.join(directory, "biome-context-probe.json")}`,
    "--only=correctness/noUnusedVariables",
    "--only=correctness/noUnusedFunctionParameters",
    "--error-on-warnings",
    "--max-diagnostics=none",
    "--reporter=json",
    `--reporter-file=${path.join(directory, `${name}.json`)}`,
    path.join(directory, `${name}.js`),
  ];
}
export function verifyEvidenceDirectory(root: string, receiptRoot: string, directory: string) {
  const evidenceRoot = path.join(root, "tmp/quality/mathjax-audit-evidence/runs");
  if (
    receiptRoot !== fs.realpathSync(root) ||
    !directory.startsWith(`${evidenceRoot}${path.sep}`) ||
    fs.realpathSync(directory) !== directory ||
    fs.lstatSync(directory).isSymbolicLink()
  )
    throw new Error("MathJax evidence directory/root mismatch");
}

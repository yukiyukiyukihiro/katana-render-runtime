import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { z } from "zod";
import { RUNTIME_UNUSED_REGRESSION_TESTS } from "../html/harness-contract-graph";
import { fileSha256 } from "../mermaid/mermaid-pair-manifest";
import { canonicalRegularFile, type FileRecord } from "../mermaid/native-build-receipt";
import { runtimeUnusedImportScan } from "./runtime-unused-import-scan";
export const source = "scripts/runtime-bundles/runtime-mathjax-audit-evidence.ts";
export const owned = "mathjax-owned-raw";
export const unicode = "mathjax-unicode-unused";
export const suffix =
  '\nconst displayed = "😀";\nconst unused_Ω = "😀";\nconsole.log(displayed);\n';
export function record(file: string): FileRecord {
  const canonical = canonicalRegularFile(file, "MathJax evidence input");
  return { path: canonical, sha256: fileSha256(canonical), size: fs.statSync(canonical).size };
}
export function mathJaxToolRecord(lookup: string): FileRecord {
  const selected = fs.statSync(lookup, { bigint: true });
  const visited = new Set<string>();
  let candidate = lookup;
  for (;;) {
    // Bun はファイルを realpath すると macOS で別のハードリンク名を返すことがある。
    const parent = fs.realpathSync(path.dirname(candidate));
    const file = path.join(parent, path.basename(candidate));
    const physical = fs.lstatSync(file, { bigint: true });
    if (physical.isFile()) {
      if (selected.dev !== physical.dev || selected.ino !== physical.ino)
        throw new Error("MathJax executable does not match the selected regular file");
      return { path: file, sha256: fileSha256(file), size: Number(physical.size) };
    }
    if (!physical.isSymbolicLink() || visited.has(file))
      throw new Error("MathJax executable does not resolve to a regular file");
    visited.add(file);
    const target = fs.readlinkSync(file);
    // 相対リンクを正規化すると、ディレクトリリンクを含む ../ の意味が変わる。
    candidate = path.isAbsolute(target)
      ? target
      : `${parent}${parent.endsWith(path.sep) ? "" : path.sep}${target}`;
  }
}
export function environment() {
  return Object.fromEntries(
    Object.entries(process.env)
      .filter(
        ([key, value]) =>
          value !== undefined && /^(PATH$|NODE_|BUN_|BIOME_|SWC_|ROLLUP_|npm_config_)/.test(key),
      )
      .sort(([left], [right]) => left.localeCompare(right)),
  );
}
export function mathJaxInputTree(root: string, tree: string) {
  const files: string[] = [];
  const directory = path.join(root, tree);
  if (fs.lstatSync(directory).isSymbolicLink())
    throw new Error("MathJax input tree contains symlink");
  for (const name of fs.readdirSync(directory, { recursive: true, encoding: "utf8" })) {
    const file = path.join(directory, name);
    const stat = fs.lstatSync(file);
    if (stat.isSymbolicLink()) throw new Error("MathJax input tree contains symlink");
    if (
      stat.isFile() &&
      !(tree === "scripts/runtime-bundles" && /(?:_test|\.test)\.ts$/.test(name))
    )
      files.push(file);
  }
  return files;
}
export function runtimeUnusedImportInputs(root: string) {
  return runtimeUnusedImportScan(root, RUNTIME_UNUSED_REGRESSION_TESTS, canonicalRegularFile);
}
export function verifyRuntimeUnusedImportPins(
  imported: ReturnType<typeof runtimeUnusedImportInputs>,
  records: FileRecord[],
): void {
  const pins = new Set(records.map((entry) => entry.path));
  for (const file of [...imported.sources, ...imported.tools])
    if (!pins.has(file)) throw new Error(`Runtime unused import is not physically pinned: ${file}`);
}
export function resolveMathJaxToolDependency(manifest: string, name: string, optional: boolean) {
  const resolver = createRequire(manifest);
  try {
    return resolver.resolve(`${name}/package.json`);
  } catch (error) {
    const code = z.object({ code: z.string() }).safeParse(error);
    if (
      code.success &&
      code.data.code === "MODULE_NOT_FOUND" &&
      optional &&
      !resolver.resolve.paths(name)?.some((directory) => fs.existsSync(path.join(directory, name)))
    )
      return null;
    if (!code.success || code.data.code !== "ERR_PACKAGE_PATH_NOT_EXPORTED") throw error;
    return nearestMathJaxToolManifest(resolver.resolve(name), name);
  }
}
function nearestMathJaxToolManifest(entry: string, name: string) {
  let directory = path.dirname(entry);
  for (;;) {
    const manifest = path.join(directory, "package.json");
    if (
      fs.existsSync(manifest) &&
      z.object({ name: z.string().optional() }).parse(JSON.parse(fs.readFileSync(manifest, "utf8")))
        .name === name
    )
      return manifest;
    if (directory === path.dirname(directory))
      throw new Error("MathJax tool dependency manifest is unresolved");
    directory = path.dirname(directory);
  }
}

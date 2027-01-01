import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileSha256 } from "../mermaid/mermaid-pair-manifest";
import {
  canonicalRegularFile,
  type FileRecord,
  verifyFileRecord,
} from "../mermaid/native-build-receipt";
import type { RuntimeBundleToolFingerprint } from "../runtime-bundles/runtime-bundle-tool-fingerprint";
export interface CatalogCaptureProducerContext {
  schema: "krr-html84-capture-producer-context-v1";
  role: "before" | "after";
  sourceManifest: { path: string; sha256: string; digest: string };
  tools: RuntimeBundleToolFingerprint;
  playwrightFiles: FileRecord[];
  os: { release: string; version: string };
  fontEnvironment?: FontEnvironment;
}
export interface FontEnvironment {
  schema: "krr-font-environment-v1";
  cacheable: boolean;
  platform: string;
  inventorySha256: string;
  recordCount: number;
  missReasons: string[];
  pythonVersion: string;
  pythonExecutableSha256?: string;
}
export function capturePlaywrightFiles(): FileRecord[] {
  const require = createRequire(import.meta.url);
  const roots = ["playwright", "playwright-core"].map((name) =>
    packageRoot(path.dirname(require.resolve(name)), name),
  );
  const files = new Map<string, FileRecord>();
  const directories = new Set<string>();
  for (const root of roots) collectDirectory(fs.realpathSync(root), directories, files);
  return [...files.values()].sort((left, right) => left.path.localeCompare(right.path));
}
function packageRoot(start: string, name: string): string {
  let current = start;
  while (true) {
    if (fs.existsSync(path.join(current, "package.json"))) return fs.realpathSync(current);
    const parent = path.dirname(current);
    if (parent === current) throw new Error(`${name} package root is unavailable`);
    current = parent;
  }
}
function collectDirectory(
  directory: string,
  directories: Set<string>,
  files: Map<string, FileRecord>,
): void {
  if (directories.has(directory)) return;
  directories.add(directory);
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const resolved = fs.realpathSync(path.join(directory, entry.name));
    if (fs.statSync(resolved).isDirectory()) collectDirectory(resolved, directories, files);
    else {
      const record: FileRecord = {
        path: canonicalRegularFile(resolved, "Playwright file"),
        sha256: fileSha256(resolved),
        size: fs.statSync(resolved).size,
      };
      verifyFileRecord(record, "Playwright file");
      files.set(record.path, record);
    }
  }
}

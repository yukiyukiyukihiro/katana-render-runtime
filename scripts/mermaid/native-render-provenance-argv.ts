import fs from "node:fs";
import path from "node:path";
import type { Fixture } from "./diagram_update_fixtures";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  canonicalRegularFile,
  type FileRecord,
  type NativeBuildReceiptSummary,
  sameFileRecords,
  verifyNativeBuildReceipt,
} from "./native-build-receipt";
import type { NativeRenderReceipt, NativeRenderRow } from "./native-render-provenance-row";
export function verifyReceiptPins(receipt: NativeRenderReceipt): NativeBuildReceiptSummary {
  const build = verifyNativeBuildReceipt(
    receipt.buildReceiptPath,
    receipt.binaryPath,
    receipt.runtimePath,
  );
  if (
    build.receiptSha256 !== receipt.buildReceiptSha256 ||
    build.sourceManifestPath !== receipt.sourceManifestPath ||
    build.sourceManifestSha256 !== receipt.sourceManifestSha256 ||
    build.sourceDigest !== receipt.sourceDigest ||
    build.sourceFileCount !== receipt.sourceFileCount ||
    build.binarySha256 !== receipt.binarySha256 ||
    build.cargoLockPath !== receipt.cargoLockPath ||
    build.cargoLockSha256 !== receipt.cargoLockSha256 ||
    !sameFileRecords(build.sourceFiles, receipt.sourceCurrentPins) ||
    !sameFileRecords(captureCodePins(), receipt.codePins) ||
    JSON.stringify(build.runtimeAssetPins) !== JSON.stringify(receipt.runtimeAssetPins)
  ) {
    throw new Error("Native render bindings differ from the current native build receipt");
  }
  for (const pin of receipt.sourceCurrentPins)
    verifyCurrentFileRecord(pin, "native source code pin");
  return build;
}
function verifyCurrentFileRecord(item: FileRecord, label: string) {
  const actualPath = canonicalRegularFile(item.path, label);
  if (
    actualPath !== item.path ||
    fs.statSync(actualPath).size !== item.size ||
    fileSha256(actualPath) !== item.sha256
  ) {
    throw new Error(`${label} changed after native rendering`);
  }
}
export function validateFixtureTempDirectory(
  row: NativeRenderRow,
  bindingsDirectory: string,
): void {
  const outputDirectory = fs.realpathSync(bindingsDirectory);
  const relative = path.relative(outputDirectory, row.tempRoot);
  if (
    !path.isAbsolute(row.tempRoot) ||
    path.resolve(row.tempRoot) !== row.tempRoot ||
    fs.realpathSync(row.tempRoot) !== row.tempRoot ||
    !fs.lstatSync(row.tempRoot).isDirectory() ||
    relative === "" ||
    relative === ".." ||
    relative.startsWith(`..${path.sep}`) ||
    path.isAbsolute(relative)
  ) {
    throw new Error(`Native CLI temporary directory is not a canonical output child: ${row.slug}`);
  }
}
export function captureCodePins(): FileRecord[] {
  const relativePaths = [
    "Justfile",
    "scripts/mermaid/native-render-provenance.ts",
    "scripts/mermaid/native-cli-process.ts",
    "scripts/mermaid/native-classic-capture.ts",
    "scripts/mermaid/native-build-receipt.ts",
    "scripts/mermaid/diagram_update_fixtures.ts",
    "scripts/mermaid/mermaid-pair-manifest.ts",
    "scripts/mermaid/official-renderer.ts",
    "scripts/mermaid/official-renderer-provenance.ts",
    "scripts/mermaid/rasterize-svg-dir.ts",
    "scripts/mermaid/raster-comparison-binding.ts",
    "scripts/mermaid/raster-production-binding.ts",
    "scripts/mermaid/reference-compare.ts",
    "scripts/mermaid/reference_pair_repository.ts",
    "scripts/mermaid/strict-svg-external-images.ts",
    "scripts/mermaid/svg-viewbox-size.ts",
    "package.json",
    "bun.lock",
  ];
  return relativePaths.map((relativePath) => currentFileRecord(path.resolve(relativePath)));
}
function currentFileRecord(filePath: string): FileRecord {
  const canonicalPath = canonicalRegularFile(filePath, "current source pin");
  return {
    path: canonicalPath,
    sha256: fileSha256(canonicalPath),
    size: fs.statSync(canonicalPath).size,
  };
}
export function nativeRenderArgv(
  binary: string,
  input: string,
  output: string,
  runtime: string,
  attestation: string,
  token: string,
): string[] {
  return [
    binary,
    "mermaid",
    "render",
    "--input",
    input,
    "--output",
    output,
    "--runtime",
    runtime,
    "--input-format",
    "diagram-source",
    "--render-attestation",
    attestation,
    "--attempt-token",
    token,
  ];
}
export function sourceAdapterPolicy(fixture: Fixture): string {
  return fixture.fenceLanguage === "zenuml" ? "zenuml-prefix-v1" : "mermaid-fence-lines-v1";
}
export function isSha256(value: string): boolean {
  return /^[a-f0-9]{64}$/.test(value);
}
export function isSafeSibling(filePath: string, directory: string): boolean {
  if (fs.existsSync(filePath) && fs.lstatSync(filePath).isSymbolicLink()) return false;
  return path.dirname(path.resolve(filePath)) === path.resolve(directory);
}

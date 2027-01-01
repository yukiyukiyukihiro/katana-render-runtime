import type { JsonValue } from "./mermaid-pair-manifest";
import type { FileRecord } from "./native-build-receipt";
export interface Options {
  fixturesDir: string;
  fixtureGlob: string;
  outputDir: string;
  binary: string;
  runtime: string;
  buildReceipt: string;
  renderConcurrency: 1 | 2;
}
export interface CliAttestationExpected {
  cliAttemptToken: string;
  pid: number | null;
  inputPath: string;
  inputSha256: string;
  binarySha256: string;
  runtimeSha256: string;
  outputSvgSha256: string | null;
  cliAttestationSha256: string | null;
  actualRenderSourceSha256: string | null;
  tempRoot?: string;
}
export interface NativeRenderRow {
  slug: string;
  markdownPath: string;
  inputMarkdownSha256: string;
  inputPath: string;
  inputSha256: string;
  inputSha256After: string;
  originalFenceSourceSha256: string;
  canonicalSourceSha256: string;
  sourceAdapterPolicy: string;
  sourceParserSha256Before: string;
  sourceParserSha256After: string;
  binaryPath: string;
  binarySha256Before: string;
  binarySha256: string;
  binarySha256After: string;
  runtimePath: string;
  runtimeSha256: string;
  buildReceiptSha256: string;
  cliAttemptToken: string;
  argv: string[];
  pid: number | null;
  exitStatus: number | null;
  signal: string | null;
  spawnError: string | null;
  stdoutPath: string;
  stdoutSha256: string;
  stderrPath: string;
  stderrSha256: string;
  outputPath: string;
  outputSvgSha256: string | null;
  inputMarkdownSha256After: string;
  cliAttestationPath: string;
  cliAttestationSha256: string | null;
  tempRoot: string;
  attestedTempDir: string | null;
  actualRenderSourceSha256: string | null;
  cliActualRenderInput: JsonValue | null;
  renderError: string | null;
}
export interface NativeRenderReceipt {
  schema: "katana-mermaid-native-render-bindings-v1";
  status: "completed" | "failed";
  diagnosticOnly: true;
  accepted: false;
  referenceMode: "strictVendorOriginal";
  referenceScope: "formal";
  workingDirectory: string;
  formalAccepted: false;
  effectiveVendorConfigObserved: false;
  vendorCacheBranchObserved: false;
  externalRuntimeConfigObserved: false;
  expectedFenceCount: number;
  expectedNonemptyCount: number;
  outputCount: number;
  sourceManifestPath: string;
  sourceManifestSha256: string;
  sourceDigest: string;
  sourceFileCount: number;
  sourceParserPath: string;
  sourceParserSha256Before: string;
  sourceParserSha256After: string;
  sourceCurrentPins: FileRecord[];
  codePins: FileRecord[];
  buildReceiptPath: string;
  buildReceiptSha256: string;
  cargoLockPath: string;
  cargoLockSha256: string;
  binaryPath: string;
  binarySha256Before: string;
  binarySha256: string;
  binarySha256After: string;
  runtimePath: string;
  runtimeSha256: string;
  runtimeAssetPins: FileRecord[];
  skippedEmpty: Array<{ slug: string; reason: string }>;
  renderConcurrency: 1 | 2;
  errors: string[];
  rows: NativeRenderRow[];
}
export interface VerifiedNativeRenderBinding {
  receiptSha256: string;
  row: NativeRenderRow;
  receipt: NativeRenderReceipt;
}
export function record(value: JsonValue | undefined, label: string): { [key: string]: JsonValue } {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`Invalid native render ${label}`);
  }
  return value;
}
export function stringField(value: { [key: string]: JsonValue }, key: string): string {
  const field = value[key];
  if (typeof field !== "string") throw new Error(`Invalid native render field: ${key}`);
  return field;
}
export function stringArray(value: JsonValue | undefined): string[] {
  if (!Array.isArray(value) || value.some((field) => typeof field !== "string")) {
    throw new Error("Invalid native render argv");
  }
  return value.filter((field): field is string => typeof field === "string");
}

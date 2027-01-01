import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { canonicalRegularFile } from "../mermaid/native-build-receipt";
import { verifyRustFactsHost } from "./runtime-rust-facts-host-fingerprint";
import {
  assertRecipes,
  defaultRustFactsHostReceipt,
  type RustFactsHostReceipt,
  rustFactsHostReceiptSchema,
} from "./runtime-rust-facts-host-input-differences";
import {
  currentRustFactsHostInputs,
  parseRustFactsHostMetadata,
  resolveRustFactsHostJust,
} from "./runtime-rust-facts-host-inputs";
import {
  rustFactsHostBinaryPath as binaryPath,
  createRustFactsHostAttemptDirectory,
  hostAttemptDirectory,
  hostBuildOutputRecord,
  hostFileRecord,
  observeRustFactsHostBinary,
  observeRustFactsHostRecipe,
  publishRustFactsHostBinary,
  type RustFactsHostMode,
  requireRustFactsHostSuccess,
} from "./runtime-rust-facts-host-protocol";
export function prepareRustFactsHost(
  root: string,
  receipt = defaultRustFactsHostReceipt(root),
): RustFactsHostReceipt {
  assertRecipes(root);
  const attempt = randomUUID();
  const directory = createRustFactsHostAttemptDirectory(root, receipt, attempt);
  const just = resolveRustFactsHostJust(root);
  if (!just.invocationPath) throw new Error("Rust facts host Just invocation is missing");
  const metadataBefore = observeRustFactsHostRecipe(
    root,
    just.invocationPath,
    "rust-facts-host-metadata",
    directory,
    "metadata-before",
  );
  requireRustFactsHostSuccess(metadataBefore.proof);
  const metadata = parseRustFactsHostMetadata(metadataBefore.stdout);
  const before = currentRustFactsHostInputs(root, metadata);
  if (!isDeepStrictEqual(just, before.tools.just))
    throw new Error("Rust facts host Just changed during metadata");
  const build = observeRustFactsHostRecipe(
    root,
    before.tools.just.invocationPath ?? before.tools.just.executable.path,
    "rust-facts-host-build",
    directory,
    "build",
  );
  requireRustFactsHostSuccess(build.proof);
  const buildOutput = hostBuildOutputRecord(binaryPath(root));
  const binary = publishRustFactsHostBinary(root, receipt, attempt, buildOutput);
  const metadataAfter = observeRustFactsHostRecipe(
    root,
    before.tools.just.invocationPath ?? before.tools.just.executable.path,
    "rust-facts-host-metadata",
    directory,
    "metadata-after",
  );
  requireRustFactsHostSuccess(metadataAfter.proof);
  const after = currentRustFactsHostInputs(
    root,
    parseRustFactsHostMetadata(metadataAfter.stdout),
    before.tools,
  );
  if (
    !isDeepStrictEqual(metadata, parseRustFactsHostMetadata(metadataAfter.stdout)) ||
    !isDeepStrictEqual(before, after)
  )
    throw new Error("Rust facts host inputs changed during preparation");
  const value = rustFactsHostReceiptSchema.parse({
    schema: "krr-rust-facts-host/v2",
    status: "prepared",
    root,
    attempt,
    inputs: after,
    buildOutput,
    binary,
    metadataBefore: metadataBefore.proof,
    build: build.proof,
    metadataAfter: metadataAfter.proof,
  });
  const temporary = path.join(path.dirname(receipt), `.receipt-${attempt}.pending.json`);
  fs.writeFileSync(temporary, JSON.stringify(value), { flag: "wx" });
  verifyRustFactsHost(root, temporary);
  if (fs.existsSync(receipt)) hostFileRecord(receipt);
  fs.renameSync(temporary, receipt);
  return value;
}
export function runRustFactsHost(
  root: string,
  mode: RustFactsHostMode,
  sourceRoot: string,
  receipt = defaultRustFactsHostReceipt(root),
) {
  const prepared = verifyRustFactsHost(root, receipt);
  assertModeInput(mode, sourceRoot);
  const directory = hostAttemptDirectory(root, receipt);
  const result = observeRustFactsHostBinary(
    root,
    prepared.binary,
    receipt,
    prepared.attempt,
    mode,
    sourceRoot,
    directory,
  );
  const current = verifyRustFactsHost(root, receipt);
  if (!isDeepStrictEqual(prepared, current))
    throw new Error("Rust facts host receipt changed during inspection");
  return result;
}
function assertModeInput(mode: RustFactsHostMode, input: string): void {
  if (!path.isAbsolute(input) || fs.realpathSync(input) !== input)
    throw new Error("Rust facts input is not canonical");
  if (mode === "macho-noso") canonicalRegularFile(input, "Rust facts manifest");
  if (mode !== "macho-noso" && !fs.lstatSync(input).isDirectory())
    throw new Error("Rust facts source root is not a directory");
}

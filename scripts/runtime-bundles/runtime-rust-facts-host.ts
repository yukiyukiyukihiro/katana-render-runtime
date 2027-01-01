import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import {
  rustFactsHostFingerprint,
  verifyRustFactsHost,
} from "./runtime-rust-facts-host-fingerprint";
import {
  defaultRustFactsHostReceipt,
  type RustFactsHostPairRun,
  type RustFactsHostRun,
} from "./runtime-rust-facts-host-input-differences";
import { prepareRustFactsHost, runRustFactsHost } from "./runtime-rust-facts-host-prepare";
import {
  hostAttemptDirectory,
  hostEnvironmentDiagnostics,
  observeRustFactsHostBinary,
  type RustFactsHostMode,
} from "./runtime-rust-facts-host-protocol";

export {
  rustFactsHostFingerprint,
  verifyRustFactsHost,
} from "./runtime-rust-facts-host-fingerprint";
export {
  defaultRustFactsHostReceipt,
  type RustFactsHostInputDifference,
  type RustFactsHostPairRun,
  type RustFactsHostReceipt,
  type RustFactsHostRun,
  rustFactsHostInputDifferences,
  rustFactsHostReceiptSchema,
} from "./runtime-rust-facts-host-input-differences";
export { prepareRustFactsHost, runRustFactsHost } from "./runtime-rust-facts-host-prepare";
export type { RustFactsHostMode } from "./runtime-rust-facts-host-protocol";
export function runRustFactsHostPair(
  root: string,
  sourceRoot: string,
  receipt = defaultRustFactsHostReceipt(root),
): RustFactsHostPairRun {
  const prepared = verifyRustFactsHost(root, receipt);
  if (
    !path.isAbsolute(sourceRoot) ||
    fs.realpathSync(sourceRoot) !== sourceRoot ||
    !fs.lstatSync(sourceRoot).isDirectory()
  )
    throw new Error("Rust facts source root is not canonical");
  const directory = hostAttemptDirectory(root, receipt);
  const nativeWidthDirectory = path.join(directory, "native-width");
  const classicDirectory = path.join(directory, "classic");
  fs.mkdirSync(nativeWidthDirectory);
  fs.mkdirSync(classicDirectory);
  const nativeWidth = observeRustFactsHostBinary(
    root,
    prepared.binary,
    receipt,
    prepared.attempt,
    "native-width",
    sourceRoot,
    nativeWidthDirectory,
  );
  const classic = observeRustFactsHostBinary(
    root,
    prepared.binary,
    receipt,
    prepared.attempt,
    "classic",
    sourceRoot,
    classicDirectory,
  );
  const current = verifyRustFactsHost(root, receipt);
  if (!isDeepStrictEqual(prepared, current))
    throw new Error("Rust facts host receipt changed during paired inspection");
  return { nativeWidth, classic };
}
function parseChildJson(result: RustFactsHostRun): unknown {
  return JSON.parse(result.stdout.toString("utf8"));
}
function writePairChildOutput(result: RustFactsHostRun): void {
  process.stderr.write(result.stderr);
  if (result.proof.exitCode !== 0 || result.proof.signal !== null || result.proof.error !== null)
    process.stderr.write(result.stdout);
  if (result.proof.error) process.stderr.write(result.proof.error);
}
if (import.meta.main) {
  const [command, root, modeOrReceipt, sourceRoot, receipt] = process.argv.slice(2);
  if (!root)
    throw new Error("Usage: prepare/verify ROOT [RECEIPT] | run ROOT MODE SOURCE_ROOT [RECEIPT]");
  if (command === "prepare") {
    const environment = hostEnvironmentDiagnostics(root);
    const prepared = prepareRustFactsHost(root, modeOrReceipt);
    if (prepared.inputs.environmentSha256 !== environment.environmentSha256)
      throw new Error("Rust facts host environment changed during preparation");
    process.stdout.write(
      `${JSON.stringify({ schema: "krr-rust-facts-host-environment-diagnostic-v1", ...environment })}\n`,
    );
  } else if (command === "verify") verifyRustFactsHost(root, modeOrReceipt);
  else if (command === "fingerprint") {
    const fingerprint = rustFactsHostFingerprint(root, modeOrReceipt);
    process.stdout.write(
      `${JSON.stringify({ schema: "krr-rust-facts-host-fingerprint-v1", fingerprint })}\n`,
    );
  } else if (
    command === "run" &&
    sourceRoot &&
    ["mathjax", "native-width", "classic", "macho-noso"].includes(modeOrReceipt ?? "")
  ) {
    const result = runRustFactsHost(root, modeOrReceipt as RustFactsHostMode, sourceRoot, receipt);
    process.stdout.write(result.stdout);
    process.stderr.write(result.stderr);
    if (result.proof.error) process.stderr.write(result.proof.error);
    process.exitCode = result.proof.exitCode ?? 1;
  } else if (command === "run" && modeOrReceipt === "native-width-classic" && sourceRoot) {
    const result = runRustFactsHostPair(root, sourceRoot, receipt);
    writePairChildOutput(result.nativeWidth);
    writePairChildOutput(result.classic);
    const failed = [result.nativeWidth, result.classic].find(
      (child) =>
        child.proof.exitCode !== 0 || child.proof.signal !== null || child.proof.error !== null,
    );
    if (failed) {
      process.exitCode =
        failed.proof.exitCode !== null && failed.proof.exitCode !== 0 ? failed.proof.exitCode : 1;
    } else {
      process.stdout.write(
        `${JSON.stringify({
          nativeWidth: parseChildJson(result.nativeWidth),
          classic: parseChildJson(result.classic),
        })}\n`,
      );
    }
  } else throw new Error("invalid Rust facts host command");
}

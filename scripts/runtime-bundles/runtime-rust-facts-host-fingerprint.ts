import { createHash } from "node:crypto";
import fs from "node:fs";
import { isDeepStrictEqual } from "node:util";
import {
  assertRecipes,
  defaultRustFactsHostReceipt,
  type RustFactsHostReceipt,
  rustFactsHostInputDifferences,
  rustFactsHostReceiptSchema,
} from "./runtime-rust-facts-host-input-differences";
import {
  currentRustFactsHostInputs,
  parseRustFactsHostMetadata,
} from "./runtime-rust-facts-host-inputs";
import {
  assertHostPhysicalRecord,
  assertRustFactsHostBinaryRecord,
  rustFactsHostBinaryPath as binaryPath,
  hostFileRecord,
  requireRustFactsHostSuccess,
  rustFactsHostArtifactPath,
} from "./runtime-rust-facts-host-protocol";
export function rustFactsHostFingerprint(
  root: string,
  receipt = defaultRustFactsHostReceipt(root),
): string {
  const prepared = verifyRustFactsHost(root, receipt);
  const semantic = {
    inputs: prepared.inputs,
    binary: {
      sha256: prepared.binary.sha256,
      size: prepared.binary.size,
      mode: prepared.binary.mode,
    },
  };
  return createHash("sha256").update(JSON.stringify(semantic)).digest("hex");
}
export function verifyRustFactsHost(
  root: string,
  receipt = defaultRustFactsHostReceipt(root),
  environment: NodeJS.ProcessEnv = process.env,
): RustFactsHostReceipt {
  const receiptRecord = hostFileRecord(receipt);
  const value = rustFactsHostReceiptSchema.parse(JSON.parse(fs.readFileSync(receipt, "utf8")));
  if (
    value.root !== root ||
    value.buildOutput.path !== binaryPath(root) ||
    value.binary.path !==
      rustFactsHostArtifactPath(root, receipt, value.attempt, value.binary.sha256) ||
    value.buildOutput.sha256 !== value.binary.sha256 ||
    value.buildOutput.size !== value.binary.size ||
    value.buildOutput.mode !== value.binary.mode
  )
    throw new Error("Rust facts host root/binary differs");
  assertRecipes(root);
  for (const [label, proof] of [
    ["rust-facts-host-metadata", value.metadataBefore],
    ["rust-facts-host-build", value.build],
    ["rust-facts-host-metadata", value.metadataAfter],
  ] as const) {
    requireRustFactsHostSuccess(proof);
    if (
      proof.cwd !== root ||
      !isDeepStrictEqual(proof.argv, [
        value.inputs.tools.just.invocationPath ?? value.inputs.tools.just.executable.path,
        label,
        root,
      ])
    )
      throw new Error("Rust facts host prepared command differs");
    assertHostPhysicalRecord(proof.stdout);
    assertHostPhysicalRecord(proof.stderr);
  }
  const metadata = parseRustFactsHostMetadata(fs.readFileSync(value.metadataBefore.stdout.path));
  const after = parseRustFactsHostMetadata(fs.readFileSync(value.metadataAfter.stdout.path));
  const currentInputs = currentRustFactsHostInputs(root, metadata, value.inputs.tools, environment);
  if (!isDeepStrictEqual(metadata, after)) throw new Error("Rust facts host metadata is stale");
  if (!isDeepStrictEqual(currentInputs, value.inputs)) {
    throw new Error(
      `Rust facts host prepared inputs are stale: ${JSON.stringify(
        rustFactsHostInputDifferences(value.inputs, currentInputs),
      )}`,
    );
  }
  assertRustFactsHostBinaryRecord(value.binary);
  assertHostPhysicalRecord(receiptRecord);
  return value;
}

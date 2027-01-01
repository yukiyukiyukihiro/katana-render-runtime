import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { z } from "zod";
import { justRecipes } from "../html/harness-contract-graph";
import {
  hostBinaryRecordSchema,
  hostBuildOutputRecordSchema,
  hostInputsSchema,
  hostProcessSchema,
  type observeRustFactsHostBinary,
} from "./runtime-rust-facts-host-protocol";
export const rustFactsHostReceiptSchema = z.strictObject({
  schema: z.literal("krr-rust-facts-host/v2"),
  status: z.literal("prepared"),
  root: z.string(),
  attempt: z.string().uuid(),
  inputs: hostInputsSchema,
  buildOutput: hostBuildOutputRecordSchema,
  binary: hostBinaryRecordSchema,
  metadataBefore: hostProcessSchema,
  build: hostProcessSchema,
  metadataAfter: hostProcessSchema,
});
export type RustFactsHostReceipt = z.infer<typeof rustFactsHostReceiptSchema>;
export type RustFactsHostRun = ReturnType<typeof observeRustFactsHostBinary>;
export type RustFactsHostInputDifference = {
  field: string;
  expectedSha256: string | null;
  actualSha256: string | null;
};
export type RustFactsHostPairRun = {
  nativeWidth: RustFactsHostRun;
  classic: RustFactsHostRun;
};
export function defaultRustFactsHostReceipt(root: string): string {
  return path.join(root, "tmp/quality/rust-facts-host/current/receipt.json");
}
function diagnosticDigest(value: unknown): string {
  const serialized = JSON.stringify(value);
  if (serialized === undefined) throw new Error("Rust facts host diagnostic value is not JSON");
  return createHash("sha256").update(serialized).digest("hex");
}
function appendInputDifference(
  differences: RustFactsHostInputDifference[],
  field: string,
  expected: unknown,
  actual: unknown,
  directDigest = false,
): void {
  if (isDeepStrictEqual(expected, actual)) return;
  differences.push({
    field,
    expectedSha256:
      expected === null ? null : directDigest ? String(expected) : diagnosticDigest(expected),
    actualSha256: actual === null ? null : directDigest ? String(actual) : diagnosticDigest(actual),
  });
}
function appendToolInputDifferences(
  differences: RustFactsHostInputDifference[],
  expected: RustFactsHostReceipt["inputs"]["tools"],
  actual: RustFactsHostReceipt["inputs"]["tools"],
): void {
  for (const name of ["just", "cargo", "rustc", "python3", "bun", "rtk"] as const) {
    const expectedTool = expected[name];
    const actualTool = actual[name];
    if (expectedTool === null || actualTool === null) {
      appendInputDifference(differences, `tools.${name}`, expectedTool, actualTool);
      continue;
    }
    appendInputDifference(
      differences,
      `tools.${name}.launcher`,
      expectedTool.launcher,
      actualTool.launcher,
    );
    appendInputDifference(
      differences,
      `tools.${name}.executable`,
      expectedTool.executable,
      actualTool.executable,
    );
    if (name === "just")
      appendInputDifference(
        differences,
        "tools.just.invocationPath",
        expected.just.invocationPath ?? null,
        actual.just.invocationPath ?? null,
      );
  }
}
function appendFileInputDifferences(
  differences: RustFactsHostInputDifference[],
  expected: RustFactsHostReceipt["inputs"]["files"],
  actual: RustFactsHostReceipt["inputs"]["files"],
): void {
  const fileCount = Math.max(expected.length, actual.length);
  for (let index = 0; index < fileCount; index += 1) {
    appendInputDifference(
      differences,
      `files[${String(index).padStart(6, "0")}]`,
      expected[index] ?? null,
      actual[index] ?? null,
    );
  }
}
/** WHY: 差分の原因を特定できるようにしつつ、パスや環境値は公開しない。 */
export function rustFactsHostInputDifferences(
  expected: RustFactsHostReceipt["inputs"],
  actual: RustFactsHostReceipt["inputs"],
): RustFactsHostInputDifference[] {
  const differences: RustFactsHostInputDifference[] = [];
  appendInputDifference(
    differences,
    "environmentSha256",
    expected.environmentSha256,
    actual.environmentSha256,
    true,
  );
  appendToolInputDifferences(differences, expected.tools, actual.tools);
  appendFileInputDifferences(differences, expected.files, actual.files);
  return differences;
}
export function assertRecipes(root: string): void {
  const recipes = justRecipes(fs.readFileSync(path.join(root, "Justfile"), "utf8"));
  const expected = {
    "rust-facts-host-build":
      '@CARGO_TARGET_DIR={{quote(root + "/target")}} {{CARGO_BUILD}} build --locked -p kdr-linter --bin mathjax_consumer_facts',
    "rust-facts-host-metadata":
      '@CARGO_TARGET_DIR={{quote(root + "/target")}} {{CARGO}} metadata --locked --format-version 1',
  };
  for (const [name, command] of Object.entries(expected))
    if (recipes.get(name)?.trim() !== command)
      throw new Error(`Rust facts host recipe changed: ${name}`);
}

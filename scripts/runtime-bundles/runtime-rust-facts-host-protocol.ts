import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { z } from "zod";
import { sha256 } from "../mermaid/mermaid-pair-manifest";
import { hostFileRecord } from "./runtime-rust-facts-host-protocol-artifact-path";
import { hostProcessSchema } from "./runtime-rust-facts-host-protocol-inputs-schema";

export {
  assertHostPhysicalRecord,
  createRustFactsHostAttemptDirectory,
  hostAttemptDirectory,
  hostBuildOutputRecord,
  hostFileRecord,
  rustFactsHostArtifactName,
  rustFactsHostArtifactPath,
} from "./runtime-rust-facts-host-protocol-artifact-path";
export {
  hostBinaryRecordSchema,
  hostBuildOutputRecordSchema,
  hostFileRecordSchema,
  hostInputsSchema,
  hostProcessSchema,
  type RustFactsHostMode,
  rustFactsHostBinaryPath,
} from "./runtime-rust-facts-host-protocol-inputs-schema";
export {
  assertRustFactsHostBinaryRecord,
  observeRustFactsHostBinary,
  observeRustFactsHostRecipe,
  publishRustFactsHostBinary,
} from "./runtime-rust-facts-host-protocol-publish-binary";
export function requireRustFactsHostSuccess(proof: z.infer<typeof hostProcessSchema>): void {
  if (proof.exitCode !== 0 || proof.signal !== null || proof.error !== null)
    throw new Error(`Rust facts host preparation failed; preserved output: ${proof.stderr.path}`);
  const observation = path.join(
    path.dirname(proof.stdout.path),
    `${path.basename(proof.stdout.path, ".stdout")}.process.json`,
  );
  hostFileRecord(observation);
  const observed = hostProcessSchema.parse(JSON.parse(fs.readFileSync(observation, "utf8")));
  if (!isDeepStrictEqual(observed, proof))
    throw new Error("Rust facts host process observation differs");
}
function selectedHostEnvironment(
  root: string,
  environment: NodeJS.ProcessEnv = process.env,
): NodeJS.ProcessEnv {
  if (
    [
      "RUSTC",
      "RUSTC_WRAPPER",
      "RUSTC_WORKSPACE_WRAPPER",
      "RUSTC_BOOTSTRAP",
      "CARGO_ENCODED_RUSTFLAGS",
    ].some((name) => environment[name])
  )
    throw new Error("Rust facts host tool override is unsupported");
  const rtk =
    environment.RTK ?? Bun.which("rtk", { cwd: root, PATH: environment.PATH ?? "" }) ?? "";
  const cargo = rtk === "" ? "cargo" : `${rtk} proxy cargo`;
  if (environment.CARGO && environment.CARGO !== cargo)
    throw new Error("Rust facts host Cargo override is unsupported");
  if (
    environment.CARGO_TARGET_DIR &&
    path.resolve(environment.CARGO_TARGET_DIR) !== path.join(root, "target")
  )
    throw new Error("Rust facts host target override is unsupported");
  const entries = Object.entries(environment).filter(([name]) =>
    /^(?:CARGO_|RUST|RTK$|CC$|AR$|PATH$|HOME$|LANG$|LC_|SOURCE_DATE_EPOCH$)/u.test(name),
  );
  const selectedEnvironment = Object.fromEntries(entries);
  selectedEnvironment.CARGO = cargo;
  selectedEnvironment.CARGO_TARGET_DIR = path.join(root, "target");
  selectedEnvironment.RUSTFLAGS ??= "-D warnings";
  return selectedEnvironment;
}
function digestSelectedHostEnvironment(environment: NodeJS.ProcessEnv): string {
  return sha256(
    Buffer.from(JSON.stringify(Object.entries(environment).sort(([a], [b]) => a.localeCompare(b)))),
  );
}
export function hostEnvironmentDigest(
  root: string,
  environment: NodeJS.ProcessEnv = process.env,
): string {
  return digestSelectedHostEnvironment(selectedHostEnvironment(root, environment));
}
export function hostEnvironmentDiagnostics(
  root: string,
  environment: NodeJS.ProcessEnv = process.env,
): { environmentSha256: string; selected: Array<{ name: string; valueSha256: string | null }> } {
  const selectedEnvironment = selectedHostEnvironment(root, environment);
  return {
    environmentSha256: digestSelectedHostEnvironment(selectedEnvironment),
    selected: Object.entries(selectedEnvironment)
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([name, value]) => ({
        name,
        valueSha256: value === undefined ? null : sha256(Buffer.from(value)),
      })),
  };
}

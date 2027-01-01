import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { z } from "zod";
import { canonicalRegularFile } from "../mermaid/native-build-receipt";
import {
  assertHostPhysicalRecord,
  hostBuildOutputRecord,
  hostBuildOutputSnapshot,
  hostFileRecord,
  rustFactsHostArtifactPath,
} from "./runtime-rust-facts-host-protocol-artifact-path";
import {
  type hostBinaryRecordSchema,
  type hostBuildOutputRecordSchema,
  hostProcessSchema,
  type RustFactsHostMode,
  rustFactsHostBinaryPath,
} from "./runtime-rust-facts-host-protocol-inputs-schema";
export function publishRustFactsHostBinary(
  root: string,
  receipt: string,
  attempt: string,
  buildOutput: z.infer<typeof hostBuildOutputRecordSchema>,
): z.infer<typeof hostBinaryRecordSchema> {
  const source = rustFactsHostBinaryPath(root);
  if (buildOutput.path !== source) throw new Error("Rust facts host build output path differs");
  const directory = path.dirname(rustFactsHostArtifactPath(root, receipt, attempt, "0".repeat(64)));
  if (!fs.existsSync(directory) || fs.realpathSync(directory) !== directory)
    throw new Error("Rust facts host attempt directory differs");
  const { bytes, record: captured } = hostBuildOutputSnapshot(source);
  if (!isDeepStrictEqual(captured, buildOutput))
    throw new Error("Rust facts host build output changed during capture");
  const digest = captured.sha256;
  const published = rustFactsHostArtifactPath(root, receipt, attempt, digest);
  if (fs.existsSync(published)) throw new Error("Rust facts host artifact already exists");
  const staged = path.join(directory, `.mathjax-consumer-facts-${randomUUID()}.pending`);
  fs.writeFileSync(staged, bytes, { flag: "wx", mode: buildOutput.mode });
  fs.chmodSync(staged, buildOutput.mode);
  const stagedRecord = hostFileRecord(staged);
  const stagedStat = fs.statSync(staged, { bigint: true });
  const sourceAfterCopy = hostBuildOutputRecord(source);
  if (
    !isDeepStrictEqual(sourceAfterCopy, buildOutput) ||
    stagedRecord.sha256 !== digest ||
    stagedRecord.size !== bytes.length ||
    (stagedStat.dev.toString() === buildOutput.device &&
      stagedStat.ino.toString() === buildOutput.inode) ||
    Number(stagedStat.mode & 0o777n) !== buildOutput.mode
  )
    throw new Error("Rust facts host build output changed during publication");
  fs.copyFileSync(staged, published, fs.constants.COPYFILE_EXCL);
  const artifact = hostFileRecord(published);
  const publishedStat = fs.statSync(published, { bigint: true });
  if (
    artifact.sha256 !== digest ||
    artifact.size !== bytes.length ||
    Number(publishedStat.mode & 0o777n) !== buildOutput.mode
  )
    throw new Error("Rust facts host artifact differs after publication");
  fs.unlinkSync(staged);
  return { ...artifact, mode: Number(publishedStat.mode & 0o777n) };
}
export function assertRustFactsHostBinaryRecord(
  expected: z.infer<typeof hostBinaryRecordSchema>,
): void {
  assertHostPhysicalRecord(expected);
  const actual = Number(fs.statSync(expected.path, { bigint: true }).mode & 0o777n);
  if (actual !== expected.mode) throw new Error("Rust facts host artifact mode changed");
}
function runObserved(root: string, argv: string[], directory: string, label: string) {
  let stdout: Buffer = Buffer.alloc(0),
    stderr: Buffer = Buffer.alloc(0);
  let exitCode: number | null = null,
    signal: string | number | null = null,
    error: string | null = null;
  try {
    const child = Bun.spawnSync(argv, {
      cwd: root,
      stdout: "pipe",
      stderr: "pipe",
      timeout: 120_000,
    });
    stdout = Buffer.from(child.stdout);
    stderr = Buffer.from(child.stderr);
    exitCode = child.exitCode;
    signal = child.signalCode ?? null;
  } catch (cause) {
    error = cause instanceof Error ? cause.message : String(cause);
  }
  const output = path.join(directory, `${label}.stdout`),
    errors = path.join(directory, `${label}.stderr`);
  fs.writeFileSync(output, stdout, { flag: "wx" });
  fs.writeFileSync(errors, stderr, { flag: "wx" });
  const proof = hostProcessSchema.parse({
    argv,
    cwd: root,
    exitCode,
    signal,
    error,
    stdout: hostFileRecord(output),
    stderr: hostFileRecord(errors),
  });
  fs.writeFileSync(path.join(directory, `${label}.process.json`), JSON.stringify(proof), {
    flag: "wx",
  });
  return { proof, stdout, stderr };
}
export function observeRustFactsHostRecipe(
  root: string,
  just: string,
  recipe: "rust-facts-host-build" | "rust-facts-host-metadata",
  directory: string,
  label: "metadata-before" | "metadata-after" | "build",
) {
  if (!path.isAbsolute(just) || path.resolve(just) !== just)
    throw new Error("Rust facts host Just invocation path differs");
  canonicalRegularFile(fs.realpathSync(just), "Rust facts host Just");
  return runObserved(root, [just, recipe, root], directory, label);
}
export function observeRustFactsHostBinary(
  root: string,
  binary: z.infer<typeof hostBinaryRecordSchema>,
  receipt: string,
  attempt: string,
  mode: RustFactsHostMode,
  sourceRoot: string,
  directory: string,
) {
  const expected = rustFactsHostArtifactPath(root, receipt, attempt, binary.sha256);
  if (binary.path !== expected) throw new Error("Rust facts executable path differs");
  assertRustFactsHostBinaryRecord(binary);
  const modes = {
    mathjax: [],
    "native-width": ["--native-width-hash"],
    classic: ["--mermaid-classic-scripts"],
    "macho-noso": ["--macho-noso"],
  };
  if (!Object.hasOwn(modes, mode)) throw new Error("unknown Rust facts host mode");
  return runObserved(root, [binary.path, ...modes[mode], sourceRoot], directory, "facts");
}

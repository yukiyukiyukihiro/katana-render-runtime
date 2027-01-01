import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { z } from "zod";
import { sha256 } from "../mermaid/mermaid-pair-manifest";
import { canonicalRegularFile, type FileRecord } from "../mermaid/native-build-receipt";
import type { hostBuildOutputRecordSchema } from "./runtime-rust-facts-host-protocol-inputs-schema";
export function rustFactsHostArtifactPath(
  root: string,
  receipt: string,
  attempt: string,
  digest: string,
): string {
  if (
    !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u.test(attempt) ||
    !/^[a-f0-9]{64}$/u.test(digest) ||
    !path.isAbsolute(root) ||
    fs.realpathSync(root) !== root ||
    path.resolve(receipt) !== receipt ||
    !receipt.startsWith(`${path.join(root, "tmp/quality/rust-facts-host")}${path.sep}`)
  )
    throw new Error("unsafe Rust facts host artifact identity");
  const executable = rustFactsHostArtifactName(digest);
  return path.join(path.dirname(receipt), `attempt-${attempt}`, executable);
}
export function rustFactsHostArtifactName(digest: string, platform = process.platform): string {
  if (!/^[a-f0-9]{64}$/u.test(digest)) throw new Error("invalid Rust facts host artifact digest");
  return `mathjax_consumer_facts-${digest}${platform === "win32" ? ".exe" : ""}`;
}
export function hostFileRecord(file: string): FileRecord {
  const label = `Rust facts host input ${file}`;
  canonicalRegularFile(file, label);
  const before = fs.statSync(file, { bigint: true });
  const bytes = fs.readFileSync(file);
  const after = fs.statSync(canonicalRegularFile(file, label), { bigint: true });
  if (
    before.dev !== after.dev ||
    before.ino !== after.ino ||
    before.size !== after.size ||
    before.mtimeNs !== after.mtimeNs ||
    before.ctimeNs !== after.ctimeNs ||
    BigInt(bytes.length) !== before.size
  )
    throw new Error("Rust facts host input changed during read");
  return { path: file, sha256: sha256(bytes), size: bytes.length };
}
export function hostBuildOutputSnapshot(file: string) {
  const canonical = canonicalRegularFile(file, "Rust facts host build output");
  const before = fs.statSync(canonical, { bigint: true });
  const bytes = fs.readFileSync(canonical);
  const after = fs.statSync(canonicalRegularFile(file, "Rust facts host build output"), {
    bigint: true,
  });
  if (
    before.dev !== after.dev ||
    before.ino !== after.ino ||
    before.mode !== after.mode ||
    before.size !== after.size ||
    before.mtimeNs !== after.mtimeNs ||
    before.ctimeNs !== after.ctimeNs ||
    BigInt(bytes.length) !== before.size
  )
    throw new Error("Rust facts host build output changed during capture");
  return {
    bytes,
    record: {
      path: file,
      sha256: sha256(bytes),
      size: bytes.length,
      device: before.dev.toString(),
      inode: before.ino.toString(),
      mode: Number(before.mode & 0o777n),
      mtimeNs: before.mtimeNs.toString(),
      ctimeNs: before.ctimeNs.toString(),
    },
  };
}
export function hostBuildOutputRecord(file: string): z.infer<typeof hostBuildOutputRecordSchema> {
  return hostBuildOutputSnapshot(file).record;
}
export function assertHostPhysicalRecord(expected: FileRecord): void {
  const actual = hostFileRecord(expected.path);
  if (
    !isDeepStrictEqual(actual, {
      path: expected.path,
      sha256: expected.sha256,
      size: expected.size,
    })
  )
    throw new Error(`Rust facts host physical proof changed: ${expected.path}`);
}
export function hostAttemptDirectory(root: string, receipt: string): string {
  if (
    !path.isAbsolute(root) ||
    fs.realpathSync(root) !== root ||
    path.resolve(receipt) !== receipt ||
    !receipt.startsWith(`${path.join(root, "tmp/quality/rust-facts-host")}${path.sep}`)
  )
    throw new Error("unsafe Rust facts host receipt destination");
  const parent = path.dirname(receipt);
  let current = parent;
  while (!fs.existsSync(current)) current = path.dirname(current);
  if (fs.realpathSync(current) !== current) throw new Error("Rust facts host destination symlink");
  fs.mkdirSync(parent, { recursive: true });
  if (fs.realpathSync(parent) !== parent) throw new Error("Rust facts host destination changed");
  return fs.mkdtempSync(path.join(parent, "attempt-"));
}
export function createRustFactsHostAttemptDirectory(
  root: string,
  receipt: string,
  attempt: string,
): string {
  const directory = rustFactsHostArtifactPath(root, receipt, attempt, "0".repeat(64));
  const attemptDirectory = path.dirname(directory);
  const parent = path.dirname(attemptDirectory);
  let current = parent;
  while (!fs.existsSync(current)) current = path.dirname(current);
  if (fs.realpathSync(current) !== current) throw new Error("Rust facts host destination symlink");
  fs.mkdirSync(parent, { recursive: true });
  if (fs.realpathSync(parent) !== parent) throw new Error("Rust facts host destination changed");
  fs.mkdirSync(attemptDirectory);
  if (fs.realpathSync(attemptDirectory) !== attemptDirectory)
    throw new Error("Rust facts host attempt directory changed");
  return attemptDirectory;
}

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileSha256, type JsonValue, parseJsonValue, sha256 } from "./mermaid-pair-manifest";
import type { BuildSourceManifest } from "./native-build-receipt-artifact-envelope";
import { fileRecordArray } from "./native-build-receipt-current-binary-identity";
import {
  canonicalRegularFile,
  type FileRecord,
  objectValue,
  shaField,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function validateBuildSource(
  value: JsonValue | undefined,
  cargoLock: FileRecord,
): {
  manifestPath: string;
  manifestSha256: string;
  sourceDigest: string;
  sourceFiles: FileRecord[];
} {
  const source = objectValue(value, "build source");
  const manifestPath = canonicalRegularFile(
    stringValue(source.manifestPath, "source manifest path"),
    "build source manifest",
  );
  const manifestSha256 = shaField(source.manifestSha256, "source manifest SHA");
  if (fileSha256(manifestPath) !== manifestSha256) {
    throw new Error("Native build source manifest changed after the build");
  }
  const manifest = parseSourceManifest(manifestPath);
  const sourceDigest = shaField(source.sourceDigest, "build source digest");
  const filesBefore = fileRecordArray(source.filesBefore, "source files before build");
  const filesAfter = fileRecordArray(source.filesAfter, "source files after build");
  if (
    manifest.digest !== sourceDigest ||
    digestFileRecords(filesBefore) !== sourceDigest ||
    digestFileRecords(filesAfter) !== sourceDigest ||
    !sameFileRecords(filesBefore, manifest.files) ||
    !sameFileRecords(filesAfter, manifest.files)
  ) {
    throw new Error("Native build source snapshots differ from the pinned source manifest");
  }
  for (const item of manifest.files) verifyFileRecord(item, "build source pin");
  if (
    !manifest.files.some((item) => item.path === cargoLock.path && item.sha256 === cargoLock.sha256)
  ) {
    throw new Error("Native build source manifest omits the bound Cargo.lock");
  }
  return { manifestPath, manifestSha256, sourceDigest, sourceFiles: manifest.files };
}
export function parseSourceManifest(manifestPath: string): BuildSourceManifest {
  return parseSourceManifestValue(
    parseJsonValue(fs.readFileSync(manifestPath, "utf8"), "build source manifest"),
  );
}
export function parseSourceManifestValue(value: JsonValue): BuildSourceManifest {
  const root = objectValue(value, "build source manifest");
  if (
    stringValue(root.schema, "source manifest schema") !== "krr-native-build-source-manifest-v1"
  ) {
    throw new Error("Native build source manifest has an unsupported schema");
  }
  const files = fileRecordArray(root.files, "source manifest files");
  const sorted = [...files].sort((left, right) =>
    Buffer.compare(Buffer.from(left.path, "utf8"), Buffer.from(right.path, "utf8")),
  );
  if (
    !sameFileRecords(files, sorted) ||
    new Set(files.map((item) => item.path)).size !== files.length
  ) {
    throw new Error("Native build source manifest paths are not unique and sorted");
  }
  const digest = shaField(root.digest, "source manifest digest");
  if (digestFileRecords(files) !== digest) {
    throw new Error("Native build source manifest digest is invalid");
  }
  return { schema: "krr-native-build-source-manifest-v1", digest, files };
}
export function digestFileRecords(records: FileRecord[]): string {
  const material = records.map((item) => `${item.path}\0${item.sha256}\0${item.size}\n`).join("");
  return sha256(Buffer.from(material, "utf8"));
}
export function assertCurrentGitSourceSet(
  workingDirectory: string,
  files: FileRecord[],
  executable = "git",
  environment?: { [key: string]: string },
) {
  const options =
    environment === undefined
      ? { cwd: workingDirectory }
      : { cwd: workingDirectory, env: environment, timeout: 30000 };
  const tracked = execFileSync(executable, ["ls-files", "-z"], options);
  const untracked = execFileSync(
    executable,
    ["ls-files", "--others", "--exclude-standard", "-z"],
    options,
  );
  const currentPaths = new Set(
    Buffer.concat([tracked, untracked])
      .toString("utf8")
      .split("\0")
      .filter((item) => item.length > 0)
      .map((item) => path.resolve(workingDirectory, item)),
  );
  const pinnedPaths = new Set(files.map((item) => item.path));
  if (
    currentPaths.size !== pinnedPaths.size ||
    [...currentPaths].some((filePath) => !pinnedPaths.has(filePath))
  ) {
    throw new Error("Native build source manifest differs from current tracked source files");
  }
}
export function sameFileRecords(left: FileRecord[], right: FileRecord[]): boolean {
  return (
    left.length === right.length &&
    left.every((item, index) => {
      const other = right[index];
      return (
        other !== undefined &&
        item.path === other.path &&
        item.sha256 === other.sha256 &&
        item.size === other.size
      );
    })
  );
}

import fs from "node:fs";
import path from "node:path";
import { type JsonValue, parseJsonValue } from "./mermaid-pair-manifest";
import { stringArray } from "./native-build-receipt-artifact-envelope";
import { fileRecordArray, sameJsonValue } from "./native-build-receipt-current-binary-identity";
import { sameFileRecords } from "./native-build-receipt-current-git-source";
import {
  type FileRecord,
  fileRecord,
  objectValue,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function sameRecord(left: FileRecord, right: FileRecord): boolean {
  return left.path === right.path && left.sha256 === right.sha256 && left.size === right.size;
}
export function sameStringArray(left: string[], right: string[]): boolean {
  return left.length === right.length && left.every((value, index) => value === right[index]);
}
export function verifyReviewedCodeManifest(manifestRecord: FileRecord, codePins: FileRecord[]) {
  verifyFileRecord(manifestRecord, "reviewed producer code manifest");
  const manifest = objectValue(
    parseJsonValue(fs.readFileSync(manifestRecord.path, "utf8"), "reviewed code manifest"),
    "reviewed code manifest",
  );
  if (
    stringValue(manifest.schema, "reviewed code manifest schema") !==
      "krr-native-build-producer-code-v1" ||
    !sameFileRecords(fileRecordArray(manifest.files, "reviewed code manifest files"), codePins)
  ) {
    throw new Error("Reviewed producer code manifest differs from its physical code pins");
  }
}
export function parseSnapshot(
  filePath: string,
  expectedLabel: string,
): { [key: string]: JsonValue } {
  const snapshot = objectValue(
    parseJsonValue(fs.readFileSync(filePath, "utf8"), `${expectedLabel} observation snapshot`),
    `${expectedLabel} observation snapshot`,
  );
  if (stringValue(snapshot.label, `${expectedLabel} snapshot label`) !== expectedLabel) {
    throw new Error(`Build observation snapshot is not labeled ${expectedLabel}`);
  }
  return snapshot;
}
export function validateSnapshotBindings(
  snapshot: { [key: string]: JsonValue },
  label: string,
  sourceFiles: FileRecord[],
  toolchain: { [key: string]: JsonValue },
  runtimePins: FileRecord[],
  codePins: FileRecord[],
  reviewedCodeManifest: FileRecord,
  cargoLock: FileRecord,
) {
  if (
    !sameFileRecords(
      fileRecordArray(snapshot.files, `${label} snapshot source files`),
      sourceFiles,
    ) ||
    !sameJsonValue(snapshot.toolchain, toolchain) ||
    !sameFileRecords(
      fileRecordArray(snapshot.runtimeAssetPins, `${label} runtime pins`),
      runtimePins,
    ) ||
    !sameRecord(fileRecord(snapshot.cargoLock, `${label} snapshot Cargo.lock`), cargoLock)
  ) {
    throw new Error(`Build ${label} observation snapshot differs from the receipt bindings`);
  }
  const pins = objectValue(snapshot.pins, `${label} snapshot pins`);
  if (
    !sameFileRecords(
      fileRecordArray(pins.runtime, `${label} snapshot pinned runtime`),
      runtimePins,
    ) ||
    !sameJsonValue(pins.toolchain, toolchain) ||
    !sameFileRecords(fileRecordArray(pins.code, `${label} snapshot code pins`), codePins) ||
    !sameRecord(
      fileRecord(pins.reviewedCodeManifest, `${label} snapshot code manifest`),
      reviewedCodeManifest,
    ) ||
    !sameRecord(fileRecord(pins.cargoLock, `${label} snapshot Cargo.lock`), cargoLock)
  ) {
    throw new Error(`Build ${label} snapshot pins do not match the receipt`);
  }
  verifyFileRecord(fileRecord(pins.state, `${label} snapshot state`), `${label} snapshot state`);
  verifyResolutionPins(pins.resolutions, label);
  verifyConfigPins(pins.config, label);
}
function verifyResolutionPins(value: JsonValue | undefined, label: string) {
  const resolutions = objectValue(value, `${label} tool resolutions`);
  if (
    !sameStringArray(Object.keys(resolutions).sort(), [
      "bash",
      "cargo",
      "git",
      "just",
      "python3",
      "rtk",
      "rustc",
      "rustup",
    ])
  ) {
    throw new Error(`Build ${label} snapshot has an incomplete tool resolution set`);
  }
  for (const [name, value] of Object.entries(resolutions)) {
    const resolution = objectValue(value, `${label} ${name} resolution`);
    const invocationPath = stringValue(
      resolution.invocationPath,
      `${label} ${name} invocation path`,
    );
    if (!path.isAbsolute(invocationPath))
      throw new Error(`Build ${label} has a nonabsolute ${name} invocation path`);
    verifyFileRecord(
      fileRecord(resolution.actual, `${label} ${name} resolved tool`),
      `${label} ${name} resolved tool`,
    );
  }
}
function verifyConfigPins(value: JsonValue | undefined, label: string) {
  const config = objectValue(value, `${label} configuration pins`);
  const absent = stringArray(config.unsupportedCargoConfigsAbsent, `${label} absent Cargo configs`);
  for (const filePath of absent) {
    if (!path.isAbsolute(filePath) || fs.existsSync(filePath)) {
      throw new Error(`Build ${label} Cargo config absence changed`);
    }
  }
  for (const item of fileRecordArray(
    config.supplementalFileHashes,
    `${label} supplemental config pins`,
  )) {
    verifyFileRecord(item, `${label} supplemental config pin`);
  }
}

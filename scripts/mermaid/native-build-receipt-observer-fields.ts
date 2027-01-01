import fs from "node:fs";
import { fileSha256, type JsonValue, parseJsonValue } from "./mermaid-pair-manifest";
import { stringArray } from "./native-build-receipt-artifact-envelope";
import { isRecord, sameJsonValue } from "./native-build-receipt-current-binary-identity";
import { sameRecord, sameStringArray } from "./native-build-receipt-snapshot-bindings";
import {
  type FileRecord,
  fileRecord,
  objectValue,
  stringValue,
} from "./native-build-receipt-summary";
export function validateCargoArtifactEvents(
  artifact: { [key: string]: JsonValue },
  buildFinished: { [key: string]: JsonValue },
  rawJson: FileRecord,
  expectedPackageId: string,
  targetPath: string,
  binary: FileRecord,
) {
  const actualTarget = objectValue(artifact.target, "Cargo artifact target");
  const filenames = stringArray(artifact.filenames, "Cargo artifact filenames");
  if (
    stringValue(actualTarget.name, "Cargo artifact target name") !== "krr" ||
    !sameStringArray(stringArray(actualTarget.kind, "Cargo artifact target kind"), ["bin"]) ||
    stringValue(actualTarget.src_path, "Cargo artifact source") !== targetPath ||
    stringValue(artifact.executable, "Cargo artifact executable") !== binary.path ||
    !filenames.includes(binary.path)
  ) {
    throw new Error("Cargo artifact does not match the pinned CLI binary and target");
  }
  const events = readCargoEvents(rawJson.path);
  const artifactEvents = events.filter(
    (event) =>
      event.reason === "compiler-artifact" &&
      event.package_id === expectedPackageId &&
      isRecord(event.target) &&
      event.target.name === "krr",
  );
  const finishedEvents = events.filter((event) => event.reason === "build-finished");
  if (
    artifactEvents.length !== 1 ||
    finishedEvents.length !== 1 ||
    !sameJsonValue(artifactEvents[0], artifact) ||
    !sameJsonValue(finishedEvents[0], buildFinished)
  ) {
    throw new Error(
      "Cargo raw JSON does not contain the attested artifact and successful completion",
    );
  }
}
export function parseObserverReceipt(receiptPath: string): { [key: string]: JsonValue } {
  return objectValue(
    parseJsonValue(fs.readFileSync(receiptPath, "utf8"), "Cargo observer receipt"),
    "Cargo observer receipt",
  );
}
export function validateObserverReceiptFields(
  observer: { [key: string]: JsonValue },
  expected: { [key: string]: JsonValue },
) {
  if (
    stringValue(observer.schema, "Cargo observer schema") !==
      "krr-native-cargo-observer-receipt-v1" ||
    stringValue(observer.status, "Cargo observer status") !== "completed" ||
    observer.diagnosticOnly !== true ||
    observer.accepted !== false ||
    stringValue(observer.attemptToken, "Cargo observer attempt token") !==
      stringValue(expected.attemptToken, "expected attempt token") ||
    !Array.isArray(observer.errors) ||
    observer.errors.length !== 0
  ) {
    throw new Error("Cargo observer receipt has an unsupported schema or status");
  }
  for (const key of [
    "request",
    "rawJson",
    "rawStderr",
    "cargo",
    "metadata",
    "metadataObservation",
  ]) {
    if (
      !sameRecord(
        fileRecord(observer[key], `observer ${key}`),
        fileRecord(expected[key], `expected ${key}`),
      )
    ) {
      throw new Error("Cargo observer receipt does not bind the same successful attempt");
    }
  }
  for (const key of [
    "sourceManifestSha256",
    "sourceDigest",
    "expectedPackage",
    "expectedTarget",
    "ownedCargo",
    "artifact",
    "buildFinished",
  ]) {
    if (!sameJsonValue(observer[key], expected[key])) {
      throw new Error("Cargo observer receipt does not bind the same successful attempt");
    }
  }
}
function readCargoEvents(filePath: string): Array<{ [key: string]: JsonValue }> {
  const lines = fs
    .readFileSync(filePath, "utf8")
    .split(/\r?\n/)
    .filter((line) => line.length > 0);
  return lines.map((line) =>
    objectValue(parseJsonValue(line, "Cargo JSON event"), "Cargo JSON event"),
  );
}
export function diskFileRecord(filePath: string): FileRecord {
  const stats = fs.statSync(filePath);
  return { path: filePath, sha256: fileSha256(filePath), size: stats.size };
}
export function jsonFileRecord(record: FileRecord): { [key: string]: JsonValue } {
  return { path: record.path, sha256: record.sha256, size: record.size };
}
export function sameStringRecord(
  left: { [key: string]: string },
  right: { [key: string]: string },
): boolean {
  const leftEntries = Object.entries(left).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  const rightEntries = Object.entries(right).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  return sameJsonValue(leftEntries, rightEntries);
}

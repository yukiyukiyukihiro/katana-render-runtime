import fs from "node:fs";
import path from "node:path";
import { type JsonValue, parseJsonValue } from "./mermaid-pair-manifest";
import {
  type FileRecord,
  fileRecord,
  integerValue,
  objectValue,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function validateNativeBuildArtifactEnvelope(
  value: JsonValue | undefined,
  attemptToken: string,
  sourceManifestSha256: string,
  sourceDigest: string,
): void {
  const proof = objectValue(value, "Cargo compiler artifact proof");
  if (
    stringValue(proof.schema, "Cargo artifact schema") !== "krr-native-cargo-artifact-v1" ||
    stringValue(proof.attemptToken, "Cargo artifact attempt token") !== attemptToken ||
    stringValue(proof.sourceManifestSha256, "Cargo artifact source manifest SHA") !==
      sourceManifestSha256 ||
    stringValue(proof.sourceDigest, "Cargo artifact source digest") !== sourceDigest
  ) {
    throw new Error("Cargo artifact proof is not bound to this source/build attempt");
  }
  const observationPin = fileRecord(proof.metadataObservation, "Cargo metadata observation");
  verifyFileRecord(observationPin, "Cargo metadata observation");
  const observation = objectValue(
    parseJsonValue(fs.readFileSync(observationPin.path, "utf8"), "Cargo metadata observation"),
    "Cargo metadata observation",
  );
  validateWriterProbeLabel(stringValue(observation.label, "Cargo metadata process label"));
}
export interface BuildSourceManifest {
  schema: "krr-native-build-source-manifest-v1";
  digest: string;
  files: FileRecord[];
}
export function validateWriterProbeLabel(label: string) {
  if (!/^probe-[1-9][0-9]*-cargo-metadata$/.test(label)) {
    throw new Error("Cargo metadata process label does not match the writer probe convention");
  }
}
export function assertReceiptStatus(root: { [key: string]: JsonValue }) {
  if (
    stringValue(root.schema, "schema") !== "krr-native-build-receipt-v1" ||
    stringValue(root.status, "status") !== "completed" ||
    root.diagnosticOnly !== true ||
    root.accepted !== false ||
    root.formalAccepted !== false ||
    root.childIssued !== true ||
    !Array.isArray(root.errors) ||
    root.errors.length !== 0 ||
    root.atomicSourceFreezeObserved !== false ||
    root.registryContentAttested !== false
  ) {
    throw new Error("Native build receipt has an unsupported schema or status");
  }
  nonemptyString(root.scope, "build receipt scope");
}
export function validateOwnedBuild(
  build: { [key: string]: JsonValue },
  expectedWorkingDirectory: string,
): string {
  const workingDirectory = stringValue(build.cwd, "build cwd");
  const startedNs = decimalBigInt(build.startedNs, "build start timestamp");
  const endedNs = decimalBigInt(build.endedNs, "build end timestamp");
  if (
    !path.isAbsolute(workingDirectory) ||
    path.resolve(workingDirectory) !== workingDirectory ||
    workingDirectory !== path.resolve(expectedWorkingDirectory) ||
    integerValue(build.pid, "build pid") < 1 ||
    integerValue(build.actualExit, "build exit") !== 0 ||
    build.reaped !== true ||
    !Array.isArray(build.errors) ||
    build.errors.length !== 0 ||
    endedNs < startedNs
  ) {
    throw new Error("Native build receipt does not contain a successful owned build");
  }
  return workingDirectory;
}
export function validateBuildCommand(build: { [key: string]: JsonValue }) {
  const argv = stringArray(build.argv, "build argv");
  const flags = stringArray(build.flags, "build flags");
  if (
    argv.length !== 4 ||
    !path.isAbsolute(argv[0] ?? "") ||
    argv[1] !== "proxy" ||
    !path.isAbsolute(argv.at(-2) ?? "") ||
    path.basename(argv.at(-2) ?? "") !== "just" ||
    argv.at(-1) !== "krr-build" ||
    !flags.includes("build") ||
    !flags.includes("-p") ||
    !flags.includes("katana-render-runtime-cli")
  ) {
    throw new Error("Native build receipt does not identify the owned krr-build target");
  }
}
export function nonemptyString(value: JsonValue | undefined, label: string): string {
  const result = stringValue(value, label);
  if (result.length === 0) throw new Error(`Invalid ${label}`);
  return result;
}
export function decimalString(value: JsonValue | undefined, label: string): string {
  const result = stringValue(value, label);
  if (!/^(0|[1-9][0-9]*)$/.test(result)) throw new Error(`Invalid ${label}`);
  return result;
}
export function decimalBigInt(value: JsonValue | undefined, label: string): bigint {
  return BigInt(decimalString(value, label));
}
export function stringArray(value: JsonValue | undefined, label: string): string[] {
  if (!Array.isArray(value) || value.some((item) => typeof item !== "string")) {
    throw new Error(`Invalid ${label}`);
  }
  return value.filter((item): item is string => typeof item === "string");
}
export function stringRecord(
  value: JsonValue | undefined,
  label: string,
): { [key: string]: string } {
  const record = objectValue(value, label);
  for (const item of Object.values(record)) {
    if (typeof item !== "string") throw new Error(`Invalid ${label}`);
  }
  return record as { [key: string]: string };
}

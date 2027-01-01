import fs from "node:fs";
import path from "node:path";
import { type JsonValue, parseJsonValue } from "./mermaid-pair-manifest";
import {
  decimalBigInt,
  stringArray,
  stringRecord,
  validateWriterProbeLabel,
} from "./native-build-receipt-artifact-envelope";
import { digestStringRecord } from "./native-build-receipt-capacity-report";
import { isRecord } from "./native-build-receipt-current-binary-identity";
import { sameStringRecord } from "./native-build-receipt-observer-fields";
import { sameRecord, sameStringArray } from "./native-build-receipt-snapshot-bindings";
import {
  type FileRecord,
  fileRecord,
  integerValue,
  objectValue,
  shaField,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function validateCargoMetadata(
  metadata: FileRecord,
  expectedPackage: { [key: string]: JsonValue },
  expectedTarget: { [key: string]: JsonValue },
  workingDirectory: string,
) {
  const root = objectValue(
    parseJsonValue(fs.readFileSync(metadata.path, "utf8"), "Cargo metadata output"),
    "Cargo metadata output",
  );
  if (root.version !== 1) throw new Error("Cargo metadata format version is not 1");
  if (stringValue(root.workspace_root, "Cargo metadata workspace root") !== workingDirectory) {
    throw new Error("Cargo metadata output describes a different workspace");
  }
  if (!Array.isArray(root.packages)) throw new Error("Cargo metadata has no package list");
  const expectedId = stringValue(expectedPackage.id, "expected package id");
  const packages = root.packages.filter(
    (item): item is { [key: string]: JsonValue } => isRecord(item) && item.id === expectedId,
  );
  if (packages.length !== 1) {
    throw new Error("Cargo metadata does not contain exactly one expected CLI package");
  }
  const pkg = packages[0];
  if (pkg === undefined) throw new Error("Cargo metadata CLI package is missing");
  if (
    pkg.name !== stringValue(expectedPackage.name, "expected package name") ||
    pkg.manifest_path !== stringValue(expectedPackage.manifestPath, "expected package manifest")
  ) {
    throw new Error("Cargo metadata CLI package differs from its pinned identity");
  }
  if (!Array.isArray(pkg.targets)) throw new Error("Cargo metadata CLI package has no targets");
  const expectedTargetName = stringValue(expectedTarget.name, "expected target name");
  const targets = pkg.targets.filter(
    (item): item is { [key: string]: JsonValue } =>
      isRecord(item) && item.name === expectedTargetName,
  );
  if (targets.length !== 1) {
    throw new Error("Cargo metadata does not contain exactly one expected krr target");
  }
  const target = targets[0];
  if (target === undefined) throw new Error("Cargo metadata krr target is missing");
  if (
    !sameStringArray(
      stringArray(target.kind, "metadata target kind"),
      stringArray(expectedTarget.kind, "expected target kind"),
    ) ||
    stringValue(target.src_path, "metadata target source") !==
      stringValue(expectedTarget.srcPath, "expected target source")
  ) {
    throw new Error("Cargo metadata krr target differs from its pinned target");
  }
}
export function validateMetadataObservation(
  observation: { [key: string]: JsonValue },
  metadata: FileRecord,
  cargo: FileRecord,
  workingDirectory: string,
  attemptToken: string,
  observedRtk: FileRecord,
  expectedEnvironment: { [key: string]: string },
) {
  const argv = stringArray(observation.argv, "Cargo metadata argv");
  const stdout = fileRecord(observation.stdout, "Cargo metadata stdout");
  const stderr = fileRecord(observation.stderr, "Cargo metadata stderr");
  verifyFileRecord(stdout, "Cargo metadata stdout");
  verifyFileRecord(stderr, "Cargo metadata stderr");
  const manifestPath = path.join(workingDirectory, "Cargo.toml");
  const label = stringValue(observation.label, "Cargo metadata process label");
  validateWriterProbeLabel(label);
  if (
    argv.length !== 10 ||
    argv[0] !== observedRtk.path ||
    argv[1] !== "proxy" ||
    argv[2] !== cargo.path ||
    argv[3] !== "metadata" ||
    argv[4] !== "--frozen" ||
    argv[5] !== "--format-version" ||
    argv[6] !== "1" ||
    argv[7] !== "--no-deps" ||
    argv[8] !== "--manifest-path" ||
    argv[9] !== manifestPath ||
    stringValue(observation.cwd, "Cargo metadata cwd") !== workingDirectory ||
    stringValue(observation.attemptToken, "Cargo metadata attempt token") !== attemptToken ||
    !sameStringRecord(
      stringRecord(observation.environment, "Cargo metadata environment"),
      expectedEnvironment,
    ) ||
    shaField(observation.environmentSha256, "Cargo metadata environment SHA") !==
      digestStringRecord(expectedEnvironment) ||
    integerValue(observation.pid, "Cargo metadata pid") < 1 ||
    integerValue(observation.actualExit, "Cargo metadata exit") !== 0 ||
    decimalBigInt(observation.endedNs, "Cargo metadata end timestamp") <
      decimalBigInt(observation.startedNs, "Cargo metadata start timestamp") ||
    observation.reaped !== true ||
    !sameRecord(stdout, metadata) ||
    !Array.isArray(observation.errors) ||
    observation.errors.length !== 0
  ) {
    throw new Error(
      "Cargo metadata process was not successfully observed for this source workspace",
    );
  }
}

import type { JsonValue } from "./mermaid-pair-manifest";
import { decimalBigInt, stringArray, stringRecord } from "./native-build-receipt-artifact-envelope";
import { digestStringRecord } from "./native-build-receipt-capacity-report";
import { sameJsonValue } from "./native-build-receipt-current-binary-identity";
import {
  diskFileRecord,
  jsonFileRecord,
  sameStringRecord,
} from "./native-build-receipt-observer-fields";
import { removeObserverEnvironment } from "./native-build-receipt-producer-environment";
import { sameRecord, sameStringArray } from "./native-build-receipt-snapshot-bindings";
import {
  type FileRecord,
  fileRecord,
  integerValue,
  shaField,
  stringValue,
} from "./native-build-receipt-summary";
export function validateObserverRequestFields(
  request: { [key: string]: JsonValue },
  expected: { [key: string]: JsonValue },
  buildEnvironment: { [key: string]: string },
) {
  if (
    stringValue(request.schema, "Cargo request schema") !==
      "krr-native-cargo-observer-request-v1" ||
    stringValue(request.attemptToken, "Cargo request attempt token") !==
      stringValue(expected.attemptToken, "expected attempt token") ||
    stringValue(request.cwd, "Cargo request cwd") !==
      stringValue(expected.workingDirectory, "expected working directory") ||
    stringValue(request.binaryPath, "Cargo request binary path") !==
      fileRecord(expected.binary, "expected binary").path ||
    stringValue(request.sourceManifestSha256, "request source manifest SHA") !==
      stringValue(expected.sourceManifestSha256, "expected source manifest SHA") ||
    stringValue(request.sourceDigest, "request source digest") !==
      stringValue(expected.sourceDigest, "expected source digest")
  ) {
    throw new Error("Cargo observer request does not bind the same attempt");
  }
  const manifestRecord = diskFileRecord(
    stringValue(expected.sourceManifestPath, "expected source manifest path"),
  );
  for (const [key, expectedValue] of [
    ["sourceManifest", jsonFileRecord(manifestRecord)],
    ["metadata", expected.metadata],
    ["metadataObservation", expected.metadataObservation],
    ["cargo", expected.cargo],
  ] as const) {
    if (
      !sameRecord(
        fileRecord(request[key], `request ${key}`),
        fileRecord(expectedValue, `expected ${key}`),
      )
    ) {
      throw new Error("Cargo observer request does not bind the same attempt");
    }
  }
  for (const key of ["expectedPackage", "expectedTarget"]) {
    if (!sameJsonValue(request[key], expected[key])) {
      throw new Error("Cargo observer request has a different package or target");
    }
  }
  if (
    !sameStringRecord(
      stringRecord(request.buildEnvironment, "outer build environment"),
      buildEnvironment,
    ) ||
    !sameStringRecord(
      stringRecord(request.environment, "Cargo child environment"),
      removeObserverEnvironment(buildEnvironment),
    )
  ) {
    throw new Error("Cargo observer request environments do not match their recorded scopes");
  }
}
export function validateOwnedCargo(
  processRecord: { [key: string]: JsonValue },
  cargo: FileRecord,
  workingDirectory: string,
  attemptToken: string,
  expectedEnvironment: { [key: string]: string },
) {
  const argv = stringArray(processRecord.argv, "owned Cargo argv");
  const startedNs = decimalBigInt(processRecord.startedNs, "owned Cargo start timestamp");
  const endedNs = decimalBigInt(processRecord.endedNs, "owned Cargo end timestamp");
  if (
    !sameStringArray(argv, [
      cargo.path,
      "build",
      "-p",
      "katana-render-runtime-cli",
      "--message-format=json-render-diagnostics",
    ]) ||
    stringValue(processRecord.cwd, "owned Cargo cwd") !== workingDirectory ||
    stringValue(processRecord.attemptToken, "owned Cargo attempt token") !== attemptToken ||
    !sameStringRecord(
      stringRecord(processRecord.environment, "owned Cargo environment"),
      expectedEnvironment,
    ) ||
    shaField(processRecord.environmentSha256, "owned Cargo environment SHA") !==
      digestStringRecord(expectedEnvironment) ||
    integerValue(processRecord.pid, "owned Cargo pid") < 1 ||
    integerValue(processRecord.actualExit, "owned Cargo exit") !== 0 ||
    endedNs < startedNs ||
    !Array.isArray(processRecord.errors) ||
    processRecord.errors.length !== 0 ||
    processRecord.reaped !== true
  ) {
    throw new Error("Cargo artifact observer did not own a successful JSON Cargo build");
  }
}

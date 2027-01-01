import fs from "node:fs";
import { type JsonValue, parseJsonValue } from "./mermaid-pair-manifest";
import { stringRecord } from "./native-build-receipt-artifact-envelope";
import { parseObserverRequest } from "./native-build-receipt-capacity-protection";
import {
  validateCargoMetadata,
  validateMetadataObservation,
} from "./native-build-receipt-cargo-metadata";
import { fileRecordArray, sameJsonValue } from "./native-build-receipt-current-binary-identity";
import { sameFileRecords } from "./native-build-receipt-current-git-source";
import {
  jsonFileRecord,
  parseObserverReceipt,
  validateObserverReceiptFields,
} from "./native-build-receipt-observer-fields";
import {
  validateObserverRequestFields,
  validateOwnedCargo,
} from "./native-build-receipt-observer-request-fields";
import { sameRecord } from "./native-build-receipt-snapshot-bindings";
import {
  type FileRecord,
  fileRecord,
  objectValue,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function validateObserverBindings(
  proof: { [key: string]: JsonValue },
  observerReceipt: FileRecord,
  request: FileRecord,
  rawJson: FileRecord,
  rawStderr: FileRecord,
  cargo: FileRecord,
  metadata: FileRecord,
  metadataObservation: FileRecord,
  sourceManifestPath: string,
  sourceManifestSha256: string,
  sourceDigest: string,
  attemptToken: string,
  expectedPackage: { [key: string]: JsonValue },
  expectedTarget: { [key: string]: JsonValue },
  ownedCargo: { [key: string]: JsonValue },
  artifact: { [key: string]: JsonValue },
  buildFinished: { [key: string]: JsonValue },
  binary: FileRecord,
  workingDirectory: string,
  sourceFiles: FileRecord[],
  rootToolchain: { [key: string]: JsonValue },
  rootRuntimePins: FileRecord[],
  buildEnvironment: { [key: string]: string },
  rootCodePins: FileRecord[],
  observedRtk: FileRecord,
) {
  const observer = parseObserverReceipt(observerReceipt.path);
  validateObserverReceiptFields(observer, {
    attemptToken,
    request: jsonFileRecord(request),
    rawJson: jsonFileRecord(rawJson),
    rawStderr: jsonFileRecord(rawStderr),
    cargo: jsonFileRecord(cargo),
    metadata: jsonFileRecord(metadata),
    metadataObservation: jsonFileRecord(metadataObservation),
    sourceManifestSha256,
    sourceDigest,
    expectedPackage,
    expectedTarget,
    ownedCargo,
    artifact,
    buildFinished,
  });
  const requestJson = parseObserverRequest(request.path);
  validateObserverRequestFields(
    requestJson,
    {
      attemptToken,
      workingDirectory,
      binary: jsonFileRecord(binary),
      sourceManifestPath,
      sourceManifestSha256,
      sourceDigest,
      metadata: jsonFileRecord(metadata),
      metadataObservation: jsonFileRecord(metadataObservation),
      cargo: jsonFileRecord(cargo),
      expectedPackage,
      expectedTarget,
    },
    buildEnvironment,
  );
  const pinsBefore = objectValue(proof.pinsBefore, "Cargo source pins before");
  const pinsAfter = objectValue(proof.pinsAfter, "Cargo source pins after");
  if (
    !sameJsonValue(pinsBefore, pinsAfter) ||
    !sameJsonValue(observer.pinsBefore, pinsBefore) ||
    !sameJsonValue(observer.pinsAfter, pinsAfter) ||
    !sameJsonValue(requestJson.pins, pinsBefore)
  ) {
    throw new Error("Cargo observer source/toolchain/runtime/code pins changed during the build");
  }
  const metadataProcess = objectValue(
    parseJsonValue(fs.readFileSync(metadataObservation.path, "utf8"), "Cargo metadata observation"),
    "Cargo metadata observation",
  );
  const childEnvironment = stringRecord(requestJson.environment, "observer Cargo environment");
  validateOwnedCargo(ownedCargo, cargo, workingDirectory, attemptToken, childEnvironment);
  const cargoStdout = fileRecord(ownedCargo.stdout, "owned Cargo stdout");
  const cargoStderr = fileRecord(ownedCargo.stderr, "owned Cargo stderr");
  verifyFileRecord(cargoStdout, "owned Cargo stdout");
  verifyFileRecord(cargoStderr, "owned Cargo stderr");
  if (!sameRecord(cargoStdout, rawJson) || !sameRecord(cargoStderr, rawStderr)) {
    throw new Error("Owned Cargo raw streams differ from the compiler event evidence");
  }
  validateMetadataObservation(
    metadataProcess,
    metadata,
    cargo,
    workingDirectory,
    attemptToken,
    observedRtk,
    childEnvironment,
  );
  validateCargoMetadata(metadata, expectedPackage, expectedTarget, workingDirectory);
  validateCompilerPins(pinsBefore, sourceFiles, rootToolchain, rootRuntimePins, rootCodePins);
}
function validateCompilerPins(
  value: { [key: string]: JsonValue },
  sourceFiles: FileRecord[],
  rootToolchain: { [key: string]: JsonValue },
  rootRuntimePins: FileRecord[],
  rootCodePins: FileRecord[],
) {
  const sourcePins = fileRecordArray(value.source, "Cargo source pins");
  const toolchainPins = objectValue(value.toolchain, "Cargo toolchain pins");
  const runtimePins = fileRecordArray(value.runtimeAssetPins, "Cargo runtime pins");
  const codePins = fileRecordArray(value.codePins, "Cargo code pins");
  if (
    !sameFileRecords(sourcePins, sourceFiles) ||
    !sameRecord(
      fileRecord(toolchainPins.rustc, "pinned rustc"),
      fileRecord(rootToolchain.rustc, "rustc"),
    ) ||
    !sameRecord(
      fileRecord(toolchainPins.cargo, "pinned Cargo"),
      fileRecord(rootToolchain.cargo, "Cargo"),
    ) ||
    stringValue(toolchainPins.rustcVersionVv, "pinned rustc version") !==
      stringValue(rootToolchain.rustcVersionVv, "rustc version") ||
    stringValue(toolchainPins.cargoVersion, "pinned Cargo version") !==
      stringValue(rootToolchain.cargoVersion, "Cargo version") ||
    !sameFileRecords(runtimePins, rootRuntimePins) ||
    !sameFileRecords(codePins, rootCodePins)
  ) {
    throw new Error("Cargo observer pins differ from the enclosing build receipt");
  }
  for (const pin of codePins) verifyFileRecord(pin, "Cargo code pin");
}

import fs from "node:fs";
import path from "node:path";
import { type JsonValue, parseJsonValue, sha256 } from "./mermaid-pair-manifest";
import { decimalBigInt, stringRecord } from "./native-build-receipt-artifact-envelope";
import {
  type BinaryIdentity,
  identityRecord,
  sameJsonValue,
  verifyCurrentBinaryIdentity,
} from "./native-build-receipt-current-binary-identity";
import {
  integerValue,
  objectValue,
  shaField,
  stringValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
import { capacityPolicyFields, capacityThresholdBytes } from "./native-cli-managed-input-schema";
export function parseObserverRequest(requestPath: string): { [key: string]: JsonValue } {
  return objectValue(
    parseJsonValue(fs.readFileSync(requestPath, "utf8"), "Cargo observer request"),
    "Cargo observer request",
  );
}
interface ProtectedIdentity extends BinaryIdentity {
  mode: number;
}
function protectedIdentity(value: JsonValue | undefined, label: string): ProtectedIdentity {
  const result = {
    ...identityRecord(value, label),
    mode: integerValue(objectValue(value, label).mode, `${label} mode`),
  };
  if (result.mode > 0o7777) throw new Error(`Invalid ${label} mode`);
  verifyFileRecord(result, label);
  verifyCurrentBinaryIdentity(result);
  if ((fs.statSync(result.path).mode & 0o7777) !== result.mode) {
    throw new Error(`${label} mode changed`);
  }
  return result;
}
export function validateNativeCapacityProtection(
  value: JsonValue | undefined,
  build: { [key: string]: JsonValue },
  compilerArtifact: { [key: string]: JsonValue },
  request: { [key: string]: JsonValue },
): string | undefined {
  const ownedCargo = objectValue(compilerArtifact.ownedCargo, "protected owned Cargo");
  const requestPins = objectValue(request.pins, "protected request pins");
  const beforePins = objectValue(compilerArtifact.pinsBefore, "protected Cargo pins before");
  const afterPins = objectValue(compilerArtifact.pinsAfter, "protected Cargo pins after");
  const environments = [
    build.environment,
    request.buildEnvironment,
    request.environment,
    ownedCargo.environment,
  ].map((item) => stringRecord(item, "protected environment"));
  if (value === undefined) {
    if (
      environments.some((env) => Object.hasOwn(env, "CARGO_CAPACITY_PROTECTED_REFS")) ||
      [requestPins, beforePins, afterPins].some((pins) => Object.hasOwn(pins, "capacityProtection"))
    ) {
      throw new Error("Native capacity protection evidence is missing");
    }
    return undefined;
  }
  const proof = objectValue(value, "native capacity protection");
  const policy = objectValue(proof.capacityPolicy, "protected capacity policy");
  const expectedPolicy = {
    ...capacityPolicyFields,
    threshold_bytes: capacityThresholdBytes,
    target: path.join(stringValue(build.cwd, "protected build cwd"), "target"),
  };
  if (
    proof.schema !== "krr-native-capacity-protection-v1" ||
    !sameJsonValue(policy, expectedPolicy) ||
    proof.attemptToken !== stringValue(build.attemptToken, "protected attempt token") ||
    decimalBigInt(proof.beforeNs, "protection before timestamp") >
      decimalBigInt(build.startedNs, "protected build start") ||
    decimalBigInt(proof.afterNs, "protection after timestamp") <
      decimalBigInt(build.endedNs, "protected build end")
  ) {
    throw new Error("Native capacity protection policy or build boundary differs");
  }
  const registry = protectedIdentity(proof.registryBefore, "protected registry before");
  protectedIdentity(proof.registryAfter, "protected registry after");
  if (!sameJsonValue(proof.registryBefore, proof.registryAfter)) {
    throw new Error("Native protected registry identity changed during build");
  }
  const rows = objectValue(
    parseJsonValue(fs.readFileSync(registry.path, "utf8"), "protected registry"),
    "protected registry",
  );
  const refCount = integerValue(rows.physicalRefCount, "protected registry physical count");
  if (
    rows.schema !== "krr-protected-refs-successor-v1" ||
    refCount === 0 ||
    proof.refCount !== refCount ||
    !Array.isArray(rows.refs) ||
    rows.refs.length !== refCount ||
    !Array.isArray(proof.refsBefore) ||
    proof.refsBefore.length !== refCount ||
    !Array.isArray(proof.refsAfter) ||
    proof.refsAfter.length !== refCount ||
    !sameJsonValue(proof.refsBefore, proof.refsAfter)
  ) {
    throw new Error("Native protected references are incomplete or changed");
  }
  const registryRows = rows.refs;
  const refs = proof.refsBefore.map((item, index) => {
    const actual = protectedIdentity(item, "protected reference");
    const expected = objectValue(registryRows[index], "protected registry reference");
    if (
      actual.path !== stringValue(expected.path, "registry ref path") ||
      actual.sha256 !== shaField(expected.sha256, "registry ref SHA") ||
      actual.size !== integerValue(expected.size, "registry ref size") ||
      actual.device !== integerValue(expected.dev, "registry ref device") ||
      actual.inode !== integerValue(expected.ino, "registry ref inode") ||
      actual.mode !== integerValue(expected.mode, "registry ref mode")
    ) {
      throw new Error("Native protected reference differs from the pinned registry");
    }
    return actual;
  });
  if (new Set(refs.map((ref) => ref.path)).size !== refCount) {
    throw new Error("Native protected reference paths are not unique");
  }
  const environment = JSON.stringify(refs.map((ref) => ref.path));
  if (
    proof.environmentValue !== environment ||
    shaField(proof.environmentSha256, "protection environment SHA") !==
      sha256(Buffer.from(environment, "utf8")) ||
    (proof.parentEnvironmentValue !== null && proof.parentEnvironmentValue !== environment) ||
    environments.some((env) => env.CARGO_CAPACITY_PROTECTED_REFS !== environment)
  ) {
    throw new Error("Native capacity protection environment differs from the derived registry");
  }
  const expectedPins = {
    registry: objectValue(proof.registryBefore, "protected registry pin"),
    refCount,
    refs: proof.refsBefore,
  };
  if (
    [requestPins, beforePins, afterPins].some(
      (pins) => !sameJsonValue(pins.capacityProtection, expectedPins),
    )
  ) {
    throw new Error("Native Cargo protection pins differ from the enclosing receipt");
  }
  return environment;
}

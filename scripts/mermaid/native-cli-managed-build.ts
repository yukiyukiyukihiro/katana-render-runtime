import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import type { NativeBuildReceiptSummary } from "./native-build-receipt";
import {
  verifyManagedExecution,
  verifyManagedSource,
  verifyManagedToolPins,
  verifyManagedToolProbes,
} from "./native-cli-managed-build-execution";
import {
  verifyJustResolutionQueries,
  verifyManagedReceiptContext,
} from "./native-cli-managed-build-just-resolution-queries";
import { verifyManagedRequest } from "./native-cli-managed-build-request";
import {
  managedObservationSchema,
  managedReceiptSchema,
  managedRequestSchema,
} from "./native-cli-managed-build-schema";
import { verifyManagedInputs } from "./native-cli-managed-inputs";
import { read, requireBound } from "./native-cli-managed-process";
export function verifyManagedNativeBuildReceipt(
  value: unknown,
  receiptPath: string,
  expectedBinary: string,
  expectedRuntime: string,
  expectedRoot: string,
): NativeBuildReceiptSummary {
  const receipt = managedReceiptSchema.parse(value);
  const attempt = verifyManagedReceiptContext(receipt, receiptPath, expectedRoot);
  verifyManagedInputs(receipt);
  const request = managedRequestSchema.parse(read(receipt.request));
  const observation = managedObservationSchema.parse(read(receipt.observation));
  verifyJustResolutionQueries(receipt, request);
  const execution =
    receipt.schema === "krr-native-cli-managed-build-v4" ? receipt.frozenBinary : receipt.binary;
  verifyManagedRequest(
    receipt,
    receiptPath,
    attempt,
    request,
    observation,
    execution,
    expectedBinary,
  );
  verifyManagedToolPins(receipt, request, observation);
  const source = verifyManagedSource(receipt, attempt, request, observation);
  verifyManagedExecution(receipt, attempt, execution, source, observation, expectedRuntime);
  verifyManagedToolProbes(receipt, request);
  const cargoLock = source.files.find((pin) => pin.path === path.join(receipt.cwd, "Cargo.lock"));
  requireBound(cargoLock !== undefined, "Cargo.lock absent");
  if (cargoLock === undefined) throw new Error("Cargo.lock absent");
  return {
    receiptPath,
    receiptSha256: fileSha256(receiptPath),
    sourceManifestPath: request.sourceManifest.path,
    sourceManifestSha256: request.sourceManifest.sha256,
    sourceDigest: source.digest,
    sourceFileCount: source.files.length,
    sourceFiles: source.files,
    binaryPath: execution.path,
    binarySha256: execution.sha256,
    cargoLockPath: cargoLock.path,
    cargoLockSha256: cargoLock.sha256,
    runtimeAssetPins: receipt.runtimeAssetPins,
  };
}

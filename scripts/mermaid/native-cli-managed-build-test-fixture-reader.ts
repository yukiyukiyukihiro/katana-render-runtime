import { buildArtifacts } from "./managed-reader-build-artifacts";
import { buildObservation } from "./managed-reader-build-observation";
import { hostToolReceipts } from "./managed-reader-host-tool-receipts";
import { metadataRequest } from "./managed-reader-metadata-request";
import { preflightEvidenceFixture } from "./managed-reader-preflight-evidence-fixture";
import { managedReceiptSchema } from "./native-cli-managed-build-schema";
export function createManagedReaderFixture(
  withCapacityCleanup = false,
  withJustDispatcher = false,
) {
  const context1 = metadataRequest(withJustDispatcher);
  const context2 = buildArtifacts(context1);
  const context3 = buildObservation(context2);
  const context4 = preflightEvidenceFixture(context3, withCapacityCleanup);
  const context5 = hostToolReceipts(context4);
  const {
    token,
    root,
    expectedSource,
    registry,
    requestPin,
    capacityPreflight,
    observationPin,
    metadata,
    hostPrebuild,
    build,
    snapshot,
    binary,
    runtime,
    toolProbes,
    justResolutionQueries,
    json,
    request,
    hostReceiptPath,
    observation,
  } = context5;

  const receipt = managedReceiptSchema.parse({
    schema: "krr-native-cli-managed-build-v3",
    status: "completed",
    accepted: true,
    attemptToken: token,
    cwd: root,
    expectedSource,
    expectedProtectedRegistry: registry,
    request: requestPin,
    capacityPreflight,
    observation: observationPin,
    metadataLifecycle: metadata.lifecycle,
    hostPrebuild,
    buildLifecycle: build.lifecycle,
    buildObservation: build.observation,
    snapshotBefore: snapshot,
    snapshotAfter: snapshot,
    binary,
    runtimeAssetPins: [runtime],
    toolProbes,
    ...(justResolutionQueries === undefined ? {} : { justResolutionQueries }),
    scope: {
      sourceEndpointsOnly: true,
      effectiveCompilerReadsProved: false,
      registryAtomicityProved: false,
      installedDependencyClosureProved: false,
      descendantClosureProved: false,
    },
  });
  const receiptPath = json(`tmp/${token}/receipt.json`, receipt).path;
  return {
    root,
    receipt,
    request,
    hostReceiptPath,
    observation,
    receiptPath,
    binaryPath: binary.path,
    runtimePath: runtime.path,
  };
}

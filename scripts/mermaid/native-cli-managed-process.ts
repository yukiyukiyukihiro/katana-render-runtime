import path from "node:path";
import {
  type ManagedObservation,
  type ManagedReceipt,
  type ManagedRequest,
  managedOwnedSchema,
} from "./native-cli-managed-build-schema";
import { read, requireBound } from "./native-cli-managed-process-owned";
import { verifyManagedArtifactRolePins } from "./native-cli-managed-raw-fd";

export { verifyManagedProcessEnvironment } from "./native-cli-managed-process-environment";
export { owned, read, requireBound, same } from "./native-cli-managed-process-owned";
export { verifyManagedArtifactRolePins } from "./native-cli-managed-raw-fd";
export function verifyManagedRoles(
  receipt: ManagedReceipt,
  request: ManagedRequest,
  observation: ManagedObservation,
  receiptPath: string,
): void {
  const attempt = path.dirname(receiptPath);
  requireBound(
    request.sourceManifest.path === path.join(attempt, "source-manifest.json") &&
      request.metadata.path === path.join(attempt, "metadata.json") &&
      request.metadataObservation.path === path.join(attempt, "metadata-observation.json"),
    "input artifact role differs",
  );
  const pins = [
    receipt.request,
    receipt.observation,
    request.sourceManifest,
    request.metadata,
    request.metadataObservation,
    receipt.buildObservation.stdout,
    receipt.buildObservation.stderr,
    receipt.metadataLifecycle,
    receipt.hostPrebuild.lifecycle,
    receipt.hostPrebuild.observation.stdout,
    receipt.hostPrebuild.observation.stderr,
    receipt.buildLifecycle,
    observation.ownedCargo.stdout,
    observation.ownedCargo.stderr,
    observation.capacityBefore,
    observation.capacityAfter,
  ];
  const metadata = managedOwnedSchema.parse(read(request.metadataObservation));
  pins.push(metadata.stderr);
  for (const probe of receipt.toolProbes)
    pins.push(probe.lifecycle, probe.observation.stdout, probe.observation.stderr);
  verifyManagedArtifactRolePins(pins, attempt);
  requireBound(
    !receipt.expectedSource.path.startsWith(`${attempt}/`) &&
      !receipt.expectedProtectedRegistry.path.startsWith(`${attempt}/`),
    "independent admission is inside attempt",
  );
}

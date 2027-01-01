import { z } from "zod";
import {
  capacityEvidence,
  cargoJson,
  cargoOwned,
  frozenManagedBuildSchemaName,
  guardPins,
  managedBuildSchemaName,
  managedOwnedSchema,
  type managedRequestSchema,
} from "./native-cli-managed-build-schema-lifecycle";
import {
  digest,
  files,
  managedCapacitySchema,
  managedFileSchema,
  managedIdentitySchema,
  managedSnapshotSchema,
  packageSchema,
  rustToolLauncherSchema,
  targetSchema,
} from "./native-cli-managed-input-schema";

export {
  frozenManagedBuildSchemaName,
  managedBuildSchemaName,
  managedCapacityObservationSchema,
  managedLifecycleSchema,
  managedOwnedSchema,
  managedRequestSchema,
} from "./native-cli-managed-build-schema-lifecycle";
export {
  managedCapacitySchema,
  managedFileSchema,
  managedIdentitySchema,
  managedSnapshotSchema,
  managedSourceSchema,
} from "./native-cli-managed-input-schema";
export const managedCapacityPreflightSchema = capacityEvidence
  .extend({
    schema: z.literal("krr-native-cli-capacity-preflight-v1"),
    cleanupObservation: managedFileSchema.nullable(),
    refreshObservation: managedFileSchema.nullable(),
  })
  .strict();
export const managedObservationSchema = z
  .object({
    schema: z.literal("krr-native-cli-guard-observation-v2"),
    status: z.literal("cargo-completed"),
    diagnosticOnly: z.literal(true),
    accepted: z.literal(false),
    attemptToken: digest,
    request: managedFileSchema,
    sourceManifest: managedFileSchema,
    sourceDigest: digest,
    metadata: managedFileSchema,
    metadataObservation: managedFileSchema,
    expectedPackage: packageSchema,
    expectedTarget: targetSchema,
    cargo: managedFileSchema,
    rustc: managedFileSchema,
    cargoLauncher: rustToolLauncherSchema,
    rustcLauncher: rustToolLauncherSchema,
    rustupResolutionQueries: z
      .array(z.object({ observation: managedOwnedSchema, lifecycle: managedFileSchema }).strict())
      .min(1),
    guardCodePins: files,
    pinsBefore: guardPins,
    pinsAfter: guardPins,
    capacityBefore: managedFileSchema,
    capacityAfter: managedFileSchema,
    capacityProtection: managedCapacitySchema,
    ownedCargo: cargoOwned,
    binaryBefore: managedIdentitySchema.nullable(),
    binaryAfter: managedIdentitySchema,
    artifact: cargoJson,
    buildFinished: cargoJson,
    errors: z.tuple([]),
    externalGroupClosureRequired: z.literal(true),
    scope: z.string(),
  })
  .strict();
const managedReceiptV3Schema = z
  .object({
    schema: z.literal(managedBuildSchemaName),
    status: z.literal("completed"),
    accepted: z.literal(true),
    attemptToken: digest,
    cwd: z.string(),
    expectedSource: managedFileSchema,
    expectedProtectedRegistry: managedFileSchema,
    request: managedFileSchema,
    capacityPreflight: managedFileSchema,
    observation: managedFileSchema,
    metadataLifecycle: managedFileSchema,
    hostPrebuild: z
      .object({
        observation: managedOwnedSchema,
        lifecycle: managedFileSchema,
        receipt: managedFileSchema,
      })
      .strict(),
    buildLifecycle: managedFileSchema,
    buildObservation: managedOwnedSchema,
    snapshotBefore: managedSnapshotSchema,
    snapshotAfter: managedSnapshotSchema,
    binary: managedIdentitySchema,
    runtimeAssetPins: files.min(1),
    toolProbes: z
      .array(z.object({ observation: managedOwnedSchema, lifecycle: managedFileSchema }).strict())
      .length(2),
    justResolutionQueries: z
      .array(z.object({ observation: managedOwnedSchema, lifecycle: managedFileSchema }).strict())
      .optional(),
    scope: z
      .object({
        sourceEndpointsOnly: z.literal(true),
        effectiveCompilerReadsProved: z.literal(false),
        registryAtomicityProved: z.literal(false),
        installedDependencyClosureProved: z.literal(false),
        descendantClosureProved: z.literal(false),
      })
      .strict(),
  })
  .strict();
const managedReceiptV4Schema = managedReceiptV3Schema
  .extend({
    schema: z.literal(frozenManagedBuildSchemaName),
    frozenBinary: managedIdentitySchema,
    frozenFrom: managedIdentitySchema,
  })
  .strict();
export const managedReceiptSchema = z.discriminatedUnion("schema", [
  managedReceiptV3Schema,
  managedReceiptV4Schema,
]);
export type ManagedReceipt = z.infer<typeof managedReceiptSchema>;
export type ManagedOwned = z.infer<typeof managedOwnedSchema>;
export type ManagedRequest = z.infer<typeof managedRequestSchema>;
export type ManagedObservation = z.infer<typeof managedObservationSchema>;

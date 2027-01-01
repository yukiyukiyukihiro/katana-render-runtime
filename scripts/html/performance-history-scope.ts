import { z } from "zod";
export const sha256 = z.string().regex(/^[a-f0-9]{64}$/);
export const referenceBuild = z.strictObject({
  schema: z.literal("krr-html-performance-reference-build-pins-v1"),
  buildArtifactSchema: z.literal("krr-html-performance-build-artifact-v3"),
  buildArtifactSha256: sha256,
  sourceSnapshotSha256: sha256,
  binarySha256: sha256,
  lockSha256: sha256,
  cargoExecutableSha256: sha256,
  rustcExecutableSha256: sha256,
  contextBeforeSha256: sha256,
});
const count = z.number().int().positive().safe();
const nonnegativeCount = z.number().int().nonnegative().safe();
const memoryPolicyV2 = z.strictObject({
  version: z.literal("html-memory-v2"),
  policySha256: sha256,
  retentionEvidenceSha256: sha256,
  candidateConditions: count,
  acceptedConditions: count,
  warmupCycles: z.literal(5),
  measuredCycles: z.literal(25),
});
const memoryPolicyV3 = memoryPolicyV2.extend({
  version: z.literal("html-memory-v3"),
});
const memoryPolicyV4 = memoryPolicyV2.extend({
  version: z.literal("html-memory-v4"),
});
const memoryPolicyV5 = memoryPolicyV2.extend({
  version: z.literal("html-memory-v5"),
});
const memoryPolicyV6 = memoryPolicyV2.extend({
  version: z.literal("html-memory-v6"),
});
export const memoryPolicy = z.discriminatedUnion("version", [
  memoryPolicyV2,
  memoryPolicyV3,
  memoryPolicyV4,
  memoryPolicyV5,
  memoryPolicyV6,
]);
const seconds = z.number().finite().nonnegative();
const phase = z
  .strictObject({
    maxSampleSeconds: seconds,
    medianSeconds: seconds,
    p95Seconds: seconds,
    maxPeakRssBytes: count,
  })
  .refine(
    (value) =>
      value.medianSeconds <= value.p95Seconds && value.p95Seconds <= value.maxSampleSeconds,
  );
export const phases = z.strictObject({
  cold_open: phase,
  full_y: phase,
  post_operation: phase,
  re_display: phase,
  same_session_resize: phase,
  warm_open: phase,
});
export const scope = z.strictObject({
  catalog: z.string().min(1),
  candidateConditions: count,
  pairedConditions: nonnegativeCount,
  candidateOnlyConditions: nonnegativeCount,
  trialsPerConditionPerPhase: count,
  candidateSamplesPerPhase: count,
  candidateAndBaselineSamplesPerPhase: count,
  phaseRecords: count,
  checks: count,
  aggregation: z.string().min(1),
});

import { fontInstanceSetDifference } from "./catalog-font-equivalence-compare-chromium-instance-layout";
import {
  type CatalogFontAcceptanceResult,
  coordinateSignature,
  type FontEquivalenceResult,
  type FontInstanceSetDifference,
  instanceSignature,
  validChromiumInstance,
} from "./catalog-font-equivalence-instance-difference";
import type { ChromiumFontInstance } from "./chromium-font-trace";
import { validateFontProvenance } from "./coretext-font-provenance";
import type { JsonValue } from "./dynamic-state";

export { compareChromiumFontInstanceToLayoutRuns } from "./catalog-font-equivalence-compare-chromium-instance-layout";
export type {
  CatalogFontAcceptanceResult,
  FontEquivalenceResult,
  FontInstanceSetDifference,
} from "./catalog-font-equivalence-instance-difference";
export function compareChromiumFontInstancesToLayoutRuns(
  instances: readonly ChromiumFontInstance[],
  krrValue: JsonValue | undefined,
  onMismatch?: (difference: FontInstanceSetDifference) => void,
): FontEquivalenceResult {
  try {
    if (instances.length === 0 || instances.some((instance) => !validChromiumInstance(instance)))
      return { established: false, reason: "Chromium font instance set is incomplete or invalid" };
    const faces = validateFontProvenance(krrValue);
    if (faces.some((face) => face.layoutRuns === undefined || face.layoutRuns.length === 0))
      return { established: false, reason: "KRR font face has no observed layout run" };
    const observed = new Set(instances.map(instanceSignature));
    const expected = new Set(
      faces.flatMap((face) =>
        (face.layoutRuns ?? []).map((run) =>
          JSON.stringify([
            face.fileSha256,
            face.faceIndex,
            JSON.parse(coordinateSignature(run.derivedAppliedDesignCoordinates)),
          ]),
        ),
      ),
    );
    if (
      expected.size === 0 ||
      observed.size !== expected.size ||
      [...observed].some((signature) => !expected.has(signature))
    ) {
      onMismatch?.(fontInstanceSetDifference(observed, expected));
      return { established: false, reason: "Chrome and KRR font instance sets differ" };
    }
    return { established: true, reason: null };
  } catch {
    return { established: false, reason: "font identity or layout provenance is incomplete" };
  }
}
export function catalogFontAcceptance(
  scores: readonly number[],
  allConditions: number,
  fontIdentityEstablished: boolean,
  rejected: readonly unknown[],
): CatalogFontAcceptanceResult {
  const accepted =
    allConditions === 84 &&
    scores.length === 84 &&
    scores.every((score) => Number.isFinite(score) && score >= 90) &&
    fontIdentityEstablished &&
    rejected.length === 0;
  return {
    acceptance: accepted,
    fontIdentityEquivalence: accepted ? "established" : "not-established",
  };
}
export function compareCatalogFontFaces(
  krrValue: JsonValue | undefined,
  chromeValue: JsonValue | undefined,
): FontEquivalenceResult {
  try {
    const krrFaces = validateFontProvenance(krrValue);
    const chromeFaces = validateFontProvenance(chromeValue);
    if (krrFaces.length === 0 || chromeFaces.length === 0)
      return { established: false, reason: "selected physical font set is empty" };
    if ([...krrFaces, ...chromeFaces].some((face) => face.coreTextDescriptor !== undefined))
      return { established: false, reason: "variable font instance identity is not established" };
    const identity = (faces: readonly { fileSha256: string; faceIndex: number }[]) =>
      [...new Set(faces.map((face) => `${face.fileSha256}:${face.faceIndex}`))].sort();
    const krrIdentity = identity(krrFaces);
    const chromeIdentity = identity(chromeFaces);
    if (JSON.stringify(krrIdentity) !== JSON.stringify(chromeIdentity))
      return { established: false, reason: "physical font file and face identities differ" };
    return { established: true, reason: null };
  } catch {
    return { established: false, reason: "physical font provenance is incomplete or invalid" };
  }
}

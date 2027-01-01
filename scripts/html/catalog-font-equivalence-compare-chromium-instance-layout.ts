import {
  coordinatesMatch,
  type DifferenceGroup,
  type FontEquivalenceResult,
  type FontInstanceSetDifference,
  type FontInstanceVariation,
  MAX_DIFFERENCE_AXES,
  MAX_DIFFERENCE_FACE_GROUPS,
  MAX_DIFFERENCE_VARIATIONS,
  validChromiumInstance,
} from "./catalog-font-equivalence-instance-difference";
import type { ChromiumFontInstance } from "./chromium-font-trace";
import { validateFontProvenance } from "./coretext-font-provenance";
import type { JsonValue } from "./dynamic-state";

function signatureProjection(signature: string): {
  physicalKey: string;
  faceIndex: number;
  variation: FontInstanceVariation;
} {
  const value: unknown = JSON.parse(signature);
  if (
    !Array.isArray(value) ||
    typeof value[0] !== "string" ||
    !Number.isSafeInteger(value[1]) ||
    !Array.isArray(value[2]) ||
    !value[2].every(
      (axis) =>
        Array.isArray(axis) &&
        axis.length === 2 &&
        Number.isInteger(axis[0]) &&
        Number.isFinite(axis[1]),
    )
  )
    throw new Error("invalid internal font instance signature");
  return {
    physicalKey: `${value[0]}:${value[1]}`,
    faceIndex: value[1],
    variation: value[2].map(([identifier, coordinate]) => [identifier, coordinate] as const),
  };
}
function boundedVariations(
  variations: Iterable<FontInstanceVariation>,
  state: { truncated: boolean },
): FontInstanceVariation[] {
  const result: FontInstanceVariation[] = [];
  for (const variation of variations) {
    if (result.length === MAX_DIFFERENCE_VARIATIONS) {
      state.truncated = true;
      break;
    }
    if (variation.length > MAX_DIFFERENCE_AXES) state.truncated = true;
    result.push(variation.slice(0, MAX_DIFFERENCE_AXES));
  }
  return result;
}
export function fontInstanceSetDifference(
  observed: ReadonlySet<string>,
  expected: ReadonlySet<string>,
): FontInstanceSetDifference {
  const groups = new Map<string, DifferenceGroup>();
  const groupFor = (projection: ReturnType<typeof signatureProjection>): DifferenceGroup => {
    let group = groups.get(projection.physicalKey);
    if (group === undefined) {
      group = { faceIndex: projection.faceIndex, chrome: new Map(), krr: new Map() };
      groups.set(projection.physicalKey, group);
    }
    return group;
  };
  for (const signature of observed) {
    if (expected.has(signature)) continue;
    const projection = signatureProjection(signature);
    groupFor(projection).chrome.set(signature, projection.variation);
  }
  for (const signature of expected) {
    if (observed.has(signature)) continue;
    const projection = signatureProjection(signature);
    groupFor(projection).krr.set(signature, projection.variation);
  }
  const state = { truncated: false };
  const differences = [...groups.entries()]
    .sort(([left], [right]) => (left < right ? -1 : left > right ? 1 : 0))
    .flatMap(([_, group], faceOrdinal) => {
      const chromeOnly = boundedVariations(group.chrome.values(), state);
      const krrOnly = boundedVariations(group.krr.values(), state);
      return chromeOnly.length === 0 && krrOnly.length === 0
        ? []
        : [{ faceOrdinal, faceIndex: group.faceIndex, chromeOnly, krrOnly }];
    });
  if (differences.length > MAX_DIFFERENCE_FACE_GROUPS) state.truncated = true;
  return {
    chromeCount: observed.size,
    krrCount: expected.size,
    groups: differences.slice(0, MAX_DIFFERENCE_FACE_GROUPS),
    truncated: state.truncated,
  };
}
export function compareChromiumFontInstanceToLayoutRuns(
  instance: ChromiumFontInstance,
  krrValue: JsonValue | undefined,
): FontEquivalenceResult {
  try {
    const faces = validateFontProvenance(krrValue);
    const matchingRuns = faces
      .filter(
        (face) =>
          face.fileSha256 === instance.physicalFileSHA256 &&
          face.faceIndex === instance.physicalFaceTtcIndex,
      )
      .flatMap((face) => face.layoutRuns ?? []);
    if (matchingRuns.length === 0)
      return { established: false, reason: "matching physical font has no observed layout run" };
    if (!validChromiumInstance(instance))
      return { established: false, reason: "Chromium font instance is incomplete or invalid" };
    if (
      !matchingRuns.some((run) => coordinatesMatch(instance, run.derivedAppliedDesignCoordinates))
    )
      return { established: false, reason: "applied design coordinates differ" };
    return { established: true, reason: null };
  } catch {
    return { established: false, reason: "font identity or layout provenance is incomplete" };
  }
}

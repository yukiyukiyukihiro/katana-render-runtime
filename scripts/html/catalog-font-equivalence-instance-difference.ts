import type { ChromiumFontInstance } from "./chromium-font-trace";
export interface FontEquivalenceResult {
  established: boolean;
  reason: string | null;
}
export interface CatalogFontAcceptanceResult {
  acceptance: boolean;
  fontIdentityEquivalence: "established" | "not-established";
}
export type FontInstanceVariation = ReadonlyArray<readonly [number, number]>;
export interface FontInstanceSetDifference {
  chromeCount: number;
  krrCount: number;
  groups: {
    faceOrdinal: number;
    faceIndex: number;
    chromeOnly: ReadonlyArray<FontInstanceVariation>;
    krrOnly: ReadonlyArray<FontInstanceVariation>;
  }[];
  truncated: boolean;
}
export const MAX_DIFFERENCE_FACE_GROUPS = 16;
export const MAX_DIFFERENCE_VARIATIONS = 16;
export const MAX_DIFFERENCE_AXES = 32;
const openTypeTag = (tag: string): number => {
  if (!/^[\x20-\x7e]{4}$/.test(tag)) throw new Error("invalid OpenType variation tag");
  return (
    ((tag.charCodeAt(0) << 24) |
      (tag.charCodeAt(1) << 16) |
      (tag.charCodeAt(2) << 8) |
      tag.charCodeAt(3)) >>>
    0
  );
};
export function coordinatesMatch(
  instance: ChromiumFontInstance,
  coordinates: readonly { tag: string; value: number }[],
): boolean {
  const expected = new Map(
    instance.coordinates.map((coordinate) => [coordinate.identifier, coordinate.value]),
  );
  const observed = new Map<number, number>();
  for (const coordinate of coordinates) {
    const identifier = openTypeTag(coordinate.tag);
    if (observed.has(identifier) || !Number.isFinite(coordinate.value)) return false;
    observed.set(identifier, coordinate.value);
  }
  if (instance.axes.length !== observed.size || instance.coordinates.length !== observed.size)
    return false;
  return (
    instance.axes.every((axis) => observed.has(axis.identifier)) &&
    [...expected].every(([identifier, value]) => Object.is(observed.get(identifier), value))
  );
}
export function validChromiumInstance(instance: ChromiumFontInstance): boolean {
  const axisIds = new Set<number>();
  for (const axis of instance.axes) {
    if (
      !Number.isInteger(axis.identifier) ||
      !Number.isFinite(axis.minimum) ||
      !Number.isFinite(axis.maximum) ||
      axis.minimum > axis.maximum ||
      axisIds.has(axis.identifier)
    )
      return false;
    axisIds.add(axis.identifier);
  }
  const coordinateIds = new Set<number>();
  for (const coordinate of instance.coordinates) {
    const axis = instance.axes.find((item) => item.identifier === coordinate.identifier);
    if (
      !Number.isInteger(coordinate.identifier) ||
      !Number.isFinite(coordinate.value) ||
      axis === undefined ||
      coordinateIds.has(coordinate.identifier) ||
      coordinate.value < axis.minimum ||
      coordinate.value > axis.maximum
    )
      return false;
    coordinateIds.add(coordinate.identifier);
  }
  if (instance.fvarTablePresent) return axisIds.size > 0 && coordinateIds.size === axisIds.size;
  return axisIds.size === 0 && coordinateIds.size === 0;
}
export function coordinateSignature(
  coordinates: readonly { tag: string; value: number }[],
): string {
  return JSON.stringify(
    coordinates
      .map((coordinate) => [openTypeTag(coordinate.tag), coordinate.value])
      .sort(([left], [right]) => Number(left) - Number(right)),
  );
}
export function instanceSignature(instance: ChromiumFontInstance): string {
  return JSON.stringify([
    instance.physicalFileSHA256,
    instance.physicalFaceTtcIndex,
    instance.coordinates
      .map((coordinate) => [coordinate.identifier, coordinate.value])
      .sort(([left], [right]) => Number(left) - Number(right)),
  ]);
}
export interface DifferenceGroup {
  faceIndex: number;
  chrome: Map<string, FontInstanceVariation>;
  krr: Map<string, FontInstanceVariation>;
}

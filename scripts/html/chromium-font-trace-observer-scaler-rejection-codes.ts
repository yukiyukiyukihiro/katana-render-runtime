import type { z } from "zod";
import {
  type actualFontSchema,
  type ChromiumFontInstance,
  coreTextCoordinatesSchema,
  type EventArgs,
  type FontAxis,
  type FontCoordinate,
  finiteNumber,
  parseJsonValue,
  SHA256,
  stringArg,
  type variationPositionSchema,
} from "./chromium-font-trace-instance";
export const parseDescriptor = (args: EventArgs): { sha: string; length: number } | undefined => {
  const sha = stringArg(args, "descriptorSHA256");
  const length = args.descriptorLength;
  return sha !== undefined &&
    SHA256.test(sha) &&
    typeof length === "number" &&
    Number.isInteger(length) &&
    length > 0
    ? { sha, length }
    : undefined;
};
export const parseTransform = (args: EventArgs): boolean => {
  const transform = parseJsonValue(stringArg(args, "transformRowMajor"));
  return Array.isArray(transform) && transform.length === 16 && transform.every(finiteNumber);
};
export type FontIdentity = Omit<ChromiumFontInstance, "paintSerials" | "join">;
export const OBSERVER_SCALER_REJECTION_CODES = [
  "observer-scaler-no-event",
  "observer-scaler-conflicting-descriptor",
  "observer-scaler-invalid-font-schema",
  "observer-scaler-invalid-variation-schema",
  "observer-scaler-missing-descriptor-path",
  "observer-scaler-file-uri-needs-normalization",
  "observer-scaler-unavailable-absolute-file",
  "observer-scaler-file-read-failed",
  "observer-scaler-file-digest-mismatch",
  "observer-scaler-static-fvar-inconsistent",
  "observer-scaler-fvar-inventory-unavailable",
  "observer-scaler-skia-position-unavailable",
  "observer-scaler-axis-count-mismatch",
  "observer-scaler-coordinate-length-mismatch",
  "observer-scaler-invalid-axis",
  "observer-scaler-duplicate-axis",
  "observer-scaler-missing-coordinate",
  "observer-scaler-excess-coordinate",
  "observer-scaler-duplicate-coordinate",
  "observer-scaler-out-of-range-coordinate",
  "observer-scaler-skia-position-contradictory",
  "observer-scaler-coretext-coordinates-origin-invalid",
  "observer-scaler-coretext-coordinates-incomplete",
  "observer-scaler-coretext-coordinates-count-invalid",
] as const;
export type ScalerRejectionToken = (typeof OBSERVER_SCALER_REJECTION_CODES)[number];
export type ParsedFontIdentity =
  | { identity: FontIdentity; rejection?: undefined }
  | { identity?: undefined; rejection: ScalerRejectionToken };
export const identityKey = (instance: FontIdentity): string =>
  JSON.stringify([
    instance.processId,
    instance.processRole,
    instance.physicalFileSHA256,
    instance.physicalFaceTtcIndex,
    instance.axes,
    instance.coordinates,
  ]);
export function validateStatic(
  actual: z.infer<typeof actualFontSchema>,
  position: z.infer<typeof variationPositionSchema>,
): boolean {
  return (
    actual.physicalFaceFvarTablePresent === false &&
    actual.axes.length === 0 &&
    (position.coordinates === undefined || position.coordinates.length === 0) &&
    position.available === false
  );
}
export type ValidatedVariation = { axes: FontAxis[]; coordinates: FontCoordinate[] };
export type ActualFont = z.infer<typeof actualFontSchema>;
function hasCoreTextCoordinateFields(value: unknown): boolean {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  return [
    "coordinatesAvailable",
    "coordinatesStatus",
    "coordinatesSource",
    "coordinateDictionaryAvailable",
    "coordinateDictionaryRawCount",
    "invalidCoordinateCount",
    "axisInventoryRawCount",
    "invalidAxisCount",
    "coordinates",
  ].some((field) => field in value);
}
export function directCoreTextCoordinates(
  actual: ActualFont,
  actualValue: unknown,
  position: z.infer<typeof variationPositionSchema>,
): FontCoordinate[] | ScalerRejectionToken | undefined {
  if (position.coordinates !== undefined || position.axisCount !== undefined)
    return "observer-scaler-skia-position-contradictory";
  if (!hasCoreTextCoordinateFields(actualValue)) return undefined;
  const directResult = coreTextCoordinatesSchema.safeParse(actualValue);
  if (!directResult.success) return "observer-scaler-coretext-coordinates-incomplete";
  const direct = directResult.data;
  if (direct.coordinatesSource !== "CoreText.CTFontCopyVariation(raw-sparse)")
    return "observer-scaler-coretext-coordinates-origin-invalid";
  if (
    actual.axes.length === 0 ||
    direct.coordinatesAvailable !== true ||
    direct.coordinatesStatus !== "observed:complete-coordinate-dictionary" ||
    direct.coordinateDictionaryAvailable !== true ||
    direct.invalidAxisCount !== 0 ||
    direct.invalidCoordinateCount !== 0 ||
    direct.coordinates === undefined
  )
    return "observer-scaler-coretext-coordinates-incomplete";
  if (
    direct.axisInventoryRawCount !== actual.axes.length ||
    direct.coordinateDictionaryRawCount !== actual.axes.length ||
    direct.coordinates.length !== actual.axes.length
  )
    return "observer-scaler-coretext-coordinates-count-invalid";
  return direct.coordinates;
}

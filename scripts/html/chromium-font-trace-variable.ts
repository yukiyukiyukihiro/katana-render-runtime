import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { z } from "zod";
import type {
  FontAxis,
  FontCoordinate,
  variationPositionSchema,
} from "./chromium-font-trace-instance";
import {
  type ActualFont,
  directCoreTextCoordinates,
  type ScalerRejectionToken,
  type ValidatedVariation,
} from "./chromium-font-trace-observer-scaler-rejection-codes";

function validateVariablePosition(
  position: z.infer<typeof variationPositionSchema>,
  axisCount: number,
): FontCoordinate[] | ScalerRejectionToken {
  if (position.available !== true) return "observer-scaler-skia-position-unavailable";
  if (position.axisCount !== axisCount) return "observer-scaler-axis-count-mismatch";
  if (position.coordinates === undefined) return "observer-scaler-coordinate-length-mismatch";
  if (position.coordinates.length < axisCount) return "observer-scaler-missing-coordinate";
  if (position.coordinates.length > axisCount) return "observer-scaler-excess-coordinate";
  return position.coordinates;
}
function validateVariableAxes(axesValue: readonly FontAxis[]): FontAxis[] | ScalerRejectionToken {
  const ids = new Set<number>();
  const axes: FontAxis[] = [];
  for (const axis of axesValue) {
    if (axis.minimum > axis.maximum) return "observer-scaler-invalid-axis";
    if (ids.has(axis.identifier)) return "observer-scaler-duplicate-axis";
    ids.add(axis.identifier);
    axes.push(axis);
  }
  return axes;
}
function validateVariableCoordinates(
  axes: readonly FontAxis[],
  coordinatesValue: readonly FontCoordinate[],
): FontCoordinate[] | ScalerRejectionToken {
  const seen = new Set<number>();
  const coordinates: FontCoordinate[] = [];
  for (const coordinate of coordinatesValue) {
    const axis = axes.find((item) => item.identifier === coordinate.identifier);
    if (axis === undefined) return "observer-scaler-excess-coordinate";
    if (seen.has(coordinate.identifier)) return "observer-scaler-duplicate-coordinate";
    if (coordinate.value < axis.minimum || coordinate.value > axis.maximum)
      return "observer-scaler-out-of-range-coordinate";
    seen.add(coordinate.identifier);
    coordinates.push(coordinate);
  }
  return seen.size === axes.length ? coordinates : "observer-scaler-missing-coordinate";
}
export function validateVariable(
  actual: ActualFont,
  actualValue: unknown,
  position: z.infer<typeof variationPositionSchema>,
): ValidatedVariation | ScalerRejectionToken {
  if (actual.physicalFaceFvarTablePresent !== true)
    return "observer-scaler-static-fvar-inconsistent";
  if (actual.axisInventoryAvailable !== true) return "observer-scaler-fvar-inventory-unavailable";
  if (position.available === false) {
    const directCoordinates = directCoreTextCoordinates(actual, actualValue, position);
    if (typeof directCoordinates === "string") return directCoordinates;
    if (directCoordinates === undefined) return "observer-scaler-skia-position-unavailable";
    const axes = validateVariableAxes(actual.axes);
    if (typeof axes === "string") return axes;
    const coordinates = validateVariableCoordinates(axes, directCoordinates);
    return typeof coordinates === "string" ? coordinates : { axes, coordinates };
  }
  const coordinates = validateVariablePosition(position, actual.axes.length);
  if (typeof coordinates === "string") return coordinates;
  const axes = validateVariableAxes(actual.axes);
  if (typeof axes === "string") return axes;
  const validatedCoordinates = validateVariableCoordinates(axes, coordinates);
  return typeof validatedCoordinates === "string"
    ? validatedCoordinates
    : { axes, coordinates: validatedCoordinates };
}
export function hasMissingDescriptorPath(actual: unknown): boolean {
  if (typeof actual !== "object" || actual === null || Array.isArray(actual)) return true;
  const descriptorURL = (actual as Record<string, unknown>).descriptorURL;
  return typeof descriptorURL !== "string" || descriptorURL.length === 0;
}
export function descriptorPathRejection(
  descriptorURL: string,
  physicalFileSha256: string,
): ScalerRejectionToken | undefined {
  if (!fs.existsSync(descriptorURL)) {
    if (descriptorURL.startsWith("file:")) return "observer-scaler-file-uri-needs-normalization";
    if (path.isAbsolute(descriptorURL)) return "observer-scaler-unavailable-absolute-file";
    return "observer-scaler-missing-descriptor-path";
  }
  try {
    const bytes = fs.readFileSync(descriptorURL);
    return createHash("sha256").update(bytes).digest("hex") === physicalFileSha256
      ? undefined
      : "observer-scaler-file-digest-mismatch";
  } catch {
    throw new Error("observer-scaler-file-read-failed");
  }
}
export function canonicalPhysicalFilePath(descriptorURL: string): string | undefined {
  if (!path.isAbsolute(descriptorURL)) return undefined;
  try {
    const canonical = fs.realpathSync(descriptorURL);
    return path.isAbsolute(canonical) && fs.statSync(canonical).isFile() ? canonical : undefined;
  } catch {
    return undefined;
  }
}

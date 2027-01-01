import type { scalerInputs } from "./chromium-font-trace-scaler-inputs";
export function variationCases({
  completeCoreText,
  mutateActual,
  variable,
  mutateScaler,
  axis,
  mutateVariable,
  coordinate,
}: ReturnType<typeof scalerInputs>) {
  return [
    {
      name: "inventory-unavailable",
      events: mutateVariable(
        (actual) => ({ ...actual, axisInventoryAvailable: false }),
        (position) => position,
      ),
      code: "observer-scaler-fvar-inventory-unavailable",
    },
    {
      name: "position-unavailable",
      events: mutateScaler(variable, (args) => ({
        ...args,
        skiaVariationPosition: JSON.stringify({ available: false }),
      })),
      code: "observer-scaler-skia-position-unavailable",
    },
    {
      name: "axis-count-mismatch",
      events: mutateVariable(
        (actual) => actual,
        (position) => ({ ...position, axisCount: 0 }),
      ),
      code: "observer-scaler-axis-count-mismatch",
    },
    {
      name: "coordinate-length-mismatch",
      events: mutateVariable(
        (actual) => actual,
        (position) => {
          const { coordinates: _coordinates, ...withoutCoordinates } = position;
          return withoutCoordinates;
        },
      ),
      code: "observer-scaler-coordinate-length-mismatch",
    },
    {
      name: "invalid-axis",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [{ ...axis, minimum: 901 }] }),
        (position) => position,
      ),
      code: "observer-scaler-invalid-axis",
    },
    {
      name: "duplicate-axis",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [axis, axis] }),
        (position) => ({ ...position, axisCount: 2, coordinates: [coordinate, coordinate] }),
      ),
      code: "observer-scaler-duplicate-axis",
    },
    {
      name: "missing-coordinate",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [axis, { ...axis, identifier: 1196445524 }] }),
        (position) => ({ ...position, axisCount: 2, coordinates: [coordinate] }),
      ),
      code: "observer-scaler-missing-coordinate",
    },
    {
      name: "excess-coordinate",
      events: mutateVariable(
        (actual) => actual,
        (position) => ({
          ...position,
          coordinates: [coordinate, { identifier: 1196445524, value: 700 }],
        }),
      ),
      code: "observer-scaler-excess-coordinate",
    },
    {
      name: "duplicate-coordinate",
      events: mutateVariable(
        (actual) => ({ ...actual, axes: [axis, { ...axis, identifier: 1196445524 }] }),
        (position) => ({ ...position, axisCount: 2, coordinates: [coordinate, coordinate] }),
      ),
      code: "observer-scaler-duplicate-coordinate",
    },
    {
      name: "out-of-range-coordinate",
      events: mutateVariable(
        (actual) => actual,
        (position) => ({ ...position, coordinates: [{ ...coordinate, value: 901 }] }),
      ),
      code: "observer-scaler-out-of-range-coordinate",
    },
    {
      name: "incomplete-coretext",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        coordinatesAvailable: false,
      })),
      code: "observer-scaler-coretext-coordinates-incomplete",
    },
    {
      name: "empty-axis-coretext",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        axes: [],
        axisInventoryRawCount: 0,
        coordinateDictionaryRawCount: 0,
        coordinates: [],
      })),
      code: "observer-scaler-coretext-coordinates-incomplete",
    },
    {
      name: "spoofed-coretext",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        coordinatesSource: "spoofed",
      })),
      code: "observer-scaler-coretext-coordinates-origin-invalid",
    },
    {
      name: "improper-coretext-count",
      events: mutateActual(completeCoreText, (actual) => ({
        ...actual,
        coordinateDictionaryRawCount: 0,
      })),
      code: "observer-scaler-coretext-coordinates-count-invalid",
    },
    {
      name: "conflicting-skia-position",
      events: mutateScaler(completeCoreText, (args) => ({
        ...args,
        skiaVariationPosition: JSON.stringify({
          available: false,
          axisCount: 1,
          coordinates: [coordinate],
        }),
      })),
      code: "observer-scaler-skia-position-contradictory",
    },
  ];
}

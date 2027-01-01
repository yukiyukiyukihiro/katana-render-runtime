import type { scalerInputs } from "./chromium-font-trace-scaler-inputs";
export function descriptorCases({
  completeCoreText,
  mutateActual,
  variable,
  valid,
  conflicting,
  mutateScaler,
  fontPath,
  axis,
}: ReturnType<typeof scalerInputs>) {
  return [
    { name: "complete-coretext", events: completeCoreText, ok: true },
    {
      name: "skia-available-ignores-extra-coretext-fields",
      events: mutateActual(variable, (actual) => ({
        ...actual,
        coordinatesAvailable: "not-a-boolean",
        coordinatesSource: 7,
      })),
      ok: true,
    },
    {
      name: "no-event",
      events: valid.filter((item) => item.name !== "scaler-font"),
      code: "observer-scaler-no-event",
    },
    { name: "conflict", events: conflicting, code: "observer-scaler-conflicting-descriptor" },
    {
      name: "invalid-font",
      events: mutateActual(valid, (actual) => ({ ...actual, postScriptName: "" })),
      code: "observer-scaler-invalid-font-schema",
    },
    {
      name: "invalid-variation",
      events: mutateScaler(variable, (args) => ({
        ...args,
        skiaVariationPosition: "not-json",
      })),
      code: "observer-scaler-invalid-variation-schema",
    },
    {
      name: "missing-descriptor-path",
      events: mutateActual(valid, (actual) => {
        const { descriptorURL: _descriptorURL, ...withoutPath } = actual;
        return withoutPath;
      }),
      code: "observer-scaler-missing-descriptor-path",
    },
    {
      name: "file-uri",
      events: mutateActual(valid, (actual) => ({
        ...actual,
        descriptorURL: `file://${fontPath}`,
      })),
      code: "observer-scaler-file-uri-needs-normalization",
    },
    {
      name: "unavailable-file",
      events: mutateActual(valid, (actual) => ({
        ...actual,
        descriptorURL: "/unavailable/fixture-font.bin",
      })),
      code: "observer-scaler-unavailable-absolute-file",
    },
    {
      name: "digest-mismatch",
      events: mutateActual(valid, (actual) => ({
        ...actual,
        physicalFileSHA256: "e".repeat(64),
      })),
      code: "observer-scaler-file-digest-mismatch",
    },
    {
      name: "static-fvar-inconsistent",
      events: mutateActual(valid, (actual) => ({ ...actual, axes: [axis] })),
      code: "observer-scaler-static-fvar-inconsistent",
    },
  ];
}

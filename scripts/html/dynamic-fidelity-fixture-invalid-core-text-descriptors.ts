import fs from "node:fs";
import path from "node:path";
import { coreTextFace } from "./dynamic-fidelity-fixture-script-real-events-evidence";
import {
  CORETEXT_TEST_AXIS_DEFAULT,
  CORETEXT_TEST_AXIS_OUT_OF_RANGE,
  CORETEXT_TEST_U32_OVERFLOW,
} from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import type { JsonValue } from "./dynamic-state";
export function invalidCoreTextDescriptors(
  fontPath: string,
  directory: string,
): Record<string, JsonValue>[] {
  const face = coreTextFace(fontPath);
  const descriptor = face.coreTextDescriptor as Record<string, JsonValue>;
  const axis = (descriptor.variationAxes as JsonValue[])[0] as Record<string, JsonValue>;
  const coordinate = (descriptor.variationCoordinates as JsonValue[])[0] as Record<
    string,
    JsonValue
  >;
  const otherPath = path.join(directory, "other-font.bin");
  fs.writeFileSync(otherPath, "other bytes");
  const canonicalOtherPath = fs.realpathSync(otherPath);
  return [
    { ...face, coreTextDescriptor: { ...descriptor, extra: true } },
    { ...face, coreTextDescriptor: { ...descriptor, urlPath: "relative/font.ttf" } },
    { ...face, coreTextDescriptor: { ...descriptor, urlPath: canonicalOtherPath } },
    { ...face, coreTextDescriptor: { ...descriptor, variationAxes: [] } },
    { ...face, coreTextDescriptor: { ...descriptor, variationCoordinates: [] } },
    { ...face, coreTextDescriptor: { ...descriptor, variationAxes: [axis, axis] } },
    {
      ...face,
      coreTextDescriptor: { ...descriptor, variationCoordinates: [coordinate, coordinate] },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationAxes: [{ ...axis, identifier: CORETEXT_TEST_U32_OVERFLOW }],
      },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationAxes: [{ ...axis, extra: true }],
      },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationAxes: [{ ...axis, minimumValue: CORETEXT_TEST_AXIS_OUT_OF_RANGE }],
      },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationAxes: [{ ...axis, defaultValue: CORETEXT_TEST_AXIS_OUT_OF_RANGE }],
      },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationCoordinates: [{ identifier: 1, value: CORETEXT_TEST_AXIS_DEFAULT }],
      },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationCoordinates: [{ ...coordinate, value: CORETEXT_TEST_AXIS_OUT_OF_RANGE }],
      },
    },
    {
      ...face,
      coreTextDescriptor: {
        ...descriptor,
        variationAxes: [{ ...axis, maximumValue: Number.POSITIVE_INFINITY }],
      },
    },
  ];
}

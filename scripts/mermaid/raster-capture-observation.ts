import { assertLoadedSvgObservation } from "./raster-capture-observation-assign-strict-svg";
import type { CaptureSnapshot, LoadedSvgObservation } from "./raster-capture-observation-snapshot";
import { type RasterCaptureState, rasterSha256 } from "./raster-production-binding";

export {
  assertLoadedSvgObservation,
  assignStrictSvg,
  observeCaptureSnapshot,
  prepareStrictSvgCapture,
} from "./raster-capture-observation-assign-strict-svg";
export {
  type CaptureSnapshot,
  type LoadedSvgObservation,
  resizeSvgCapture,
  type SvgCaptureSizingMode,
} from "./raster-capture-observation-snapshot";
export function closeCaptureObservation(
  expectedInput: Buffer,
  loaded: LoadedSvgObservation,
  before: CaptureSnapshot,
  after: CaptureSnapshot,
): RasterCaptureState {
  assertLoadedSvgObservation(expectedInput, loaded);
  if (
    before.svgHtml !== loaded.expectedSvgSerialization ||
    after.svgHtml !== loaded.expectedSvgSerialization
  ) {
    throw new Error("Captured SVG differs from expected parsed input");
  }
  if (
    before.domHtml !== after.domHtml ||
    before.svgHtml !== after.svgHtml ||
    JSON.stringify(before.bounds) !== JSON.stringify(after.bounds) ||
    JSON.stringify(before.viewport) !== JSON.stringify(after.viewport) ||
    before.deviceScaleFactor !== after.deviceScaleFactor ||
    before.theme !== after.theme ||
    !before.fontsReady ||
    !after.fontsReady ||
    !before.imagesDecoded ||
    !after.imagesDecoded
  ) {
    throw new Error("Strict raster capture observation changed or readiness failed");
  }
  return {
    domSha256Before: rasterSha256(Buffer.from(before.domHtml)),
    domSha256After: rasterSha256(Buffer.from(after.domHtml)),
    svg: {
      policy: loaded.policy,
      inputSha256: rasterSha256(expectedInput),
      expectedDomSha256: rasterSha256(Buffer.from(loaded.expectedSvgSerialization)),
      assignedDomSha256: rasterSha256(Buffer.from(loaded.assignedSvgSerialization)),
      beforeDomSha256: rasterSha256(Buffer.from(before.svgHtml)),
      endDomSha256: rasterSha256(Buffer.from(after.svgHtml)),
    },
    bounds: before.bounds,
    viewport: before.viewport,
    deviceScaleFactor: before.deviceScaleFactor,
    theme: before.theme,
    resized: false,
    fontsReady: true,
    imagesDecoded: true,
  };
}

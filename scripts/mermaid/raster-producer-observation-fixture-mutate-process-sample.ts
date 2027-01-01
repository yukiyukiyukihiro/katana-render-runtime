import type { CaptureSnapshot, LoadedSvgObservation } from "./raster-capture-observation";
import type { processSample } from "./raster-producer-observation-fixture-session";
import { rasterSha256 } from "./raster-production-binding";

type ProcessMutation = "pid" | "closure" | "parent" | "start" | "collector";
export function mutateProcessSample(
  input: ReturnType<typeof processSample>,
  field: ProcessMutation,
): void {
  switch (field) {
    case "pid":
      input.browser.pid = 105;
      return;
    case "closure":
      input.beforeEndEqual = false;
      return;
    case "parent": {
      const parent = input.parentChain[0];
      if (parent === undefined) throw new Error("Missing synthetic browser parent");
      parent.parentPid = 999;
      return;
    }
    case "start": {
      const producer = input.parentChain[1];
      if (producer === undefined) throw new Error("Missing synthetic producer parent");
      producer.startIdentity = "reused-producer";
      return;
    }
    case "collector":
      input.collector.parentPid = 999;
  }
}
export function captureSample(): CaptureSnapshot {
  return {
    domHtml: "unit capture",
    svgHtml: "unit svg",
    bounds: { x: 0, y: 0, width: 10, height: 20 },
    viewport: { width: 1520, height: 845 },
    deviceScaleFactor: 1,
    theme: "dark",
    fontsReady: true,
    imagesDecoded: true,
  };
}
export const rawSvg = Buffer.from("synthetic expected raw SVG bytes");
export function loadedSample(): LoadedSvgObservation {
  return {
    policy: "browser-domparser-html-svg-outerhtml-v1",
    inputSha256: rasterSha256(rawSvg),
    expectedSvgSerialization: captureSample().svgHtml,
    assignedSvgSerialization: captureSample().svgHtml,
  };
}

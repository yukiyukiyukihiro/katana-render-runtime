import fs from "node:fs";
import path from "node:path";
import { collectRuntimeBundleToolFingerprint } from "../runtime-bundles/runtime-bundle-tool-fingerprint";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export const CORETEXT_FIXTURE_AXIS_ID = 2_003_265_652;
export const CORETEXT_FIXTURE_AXIS_MINIMUM = 100;
export const CORETEXT_FIXTURE_AXIS_MAXIMUM = 900;
export const CORETEXT_FIXTURE_AXIS_DEFAULT = 400;
export type JsonObject = { [key: string]: JsonValue };
export const producerTools = collectRuntimeBundleToolFingerprint();
type NavigationLinkFixture = JsonObject & {
  pointerTrace: JsonValue[];
  frame: { generation: number; contentHeight: number; scrollY: number };
  scrollY: number;
};
type NavigationFixture = { links: NavigationLinkFixture[]; targetNodeId: number };
type PointerTraceOptions = {
  startGeneration: number;
  startScrollY: number;
  finalScrollY: number;
};
export type Viewport = { width: number; height: number; scale: number };
export const viewports: Viewport[] = [
  { width: 1280, height: 900, scale: 1 },
  { width: 960, height: 720, scale: 1 },
  { width: 620, height: 900, scale: 1 },
];
export function navigationLinkFixtures(
  temporary: string,
  png: string,
  sourceSha: string,
  index: number,
  viewportHeight: number,
): NavigationFixture {
  const destinations = ["#a", "#b", "#c"];
  const firstTargetNodeId = 10 + index * destinations.length;
  const finalScrollY = 30 + destinations.length - 1;
  const contentHeight = viewportHeight + finalScrollY;
  const links = destinations.map((destination, linkIndex) => {
    const capturePath = path.join(temporary, `navigation-${index}-${linkIndex}.png`);
    fs.copyFileSync(png, capturePath);
    const scrollY = 30 + linkIndex;
    const previousScrollY = linkIndex === 0 ? 0 : 29 + linkIndex;
    const startGeneration = 1 + linkIndex * 3;
    const targetNodeId = firstTargetNodeId + linkIndex;
    const hashBefore = linkIndex === 0 ? "" : (destinations[linkIndex - 1] ?? "");
    return {
      destination,
      hash: destination,
      scrollY,
      capturePath,
      captureSha256: sha256File(capturePath),
      targetVisible: true,
      hashBefore,
      hashAfter: destination,
      frame: { generation: startGeneration + 3, contentHeight, scrollY },
      pointerTrace: pointerTrace(targetNodeId, 20 + linkIndex * 10, {
        startGeneration,
        startScrollY: previousScrollY,
        finalScrollY: scrollY,
      }),
      sourceSha256: sourceSha,
    };
  });
  return { links, targetNodeId: firstTargetNodeId };
}
function pointerTrace(
  targetNodeId: number,
  coordinate: number,
  options: PointerTraceOptions,
): JsonValue[] {
  return ["move", "down", "up"].map((kind, index) => ({
    kind,
    targetNodeId,
    x: coordinate,
    y: coordinate,
    preFrame: {
      generation: options.startGeneration + index,
      scrollY: options.startScrollY,
    },
    postFrame: {
      generation: options.startGeneration + index + 1,
      scrollY: index === 2 ? options.finalScrollY : options.startScrollY,
    },
  }));
}
export function scriptRealEventSteps(initial: JsonValue, shifted: JsonValue): JsonValue[] {
  return [
    ...pointerTrace(2, 20, { startGeneration: 1, startScrollY: 0, finalScrollY: 0 }),
    { kind: "text", targetNodeId: 2, text: "入力", stateBefore: initial, stateAfter: initial },
    { kind: "key_down", targetNodeId: 2, key: "Shift", stateBefore: initial, stateAfter: shifted },
    { kind: "key_up", targetNodeId: 2, key: "Shift", stateBefore: shifted, stateAfter: shifted },
    ...pointerTrace(4, 40, { startGeneration: 7, startScrollY: 0, finalScrollY: 0 }),
  ];
}
export function scriptRealEventRecords(
  initial: JsonValue,
  shifted: JsonValue,
  expected: JsonValue,
): JsonValue[] {
  return [
    { type: "focus", targetNodeId: 2, focused: true, stateBefore: initial, stateAfter: initial },
    { type: "input", targetNodeId: 2, stateBefore: initial, stateAfter: initial },
    { type: "keydown", targetNodeId: 2, key: "Shift", stateBefore: initial, stateAfter: shifted },
    { type: "keyup", targetNodeId: 2, key: "Shift", stateBefore: shifted, stateAfter: shifted },
    { type: "click", targetNodeId: 4, stateBefore: shifted, stateAfter: expected },
    { type: "submit", targetNodeId: 3, stateBefore: shifted, stateAfter: expected },
  ];
}
export function viewportPng(temporary: string, viewport: Viewport): string {
  const png = path.join(temporary, `${viewport.width}x${viewport.height}.png`);
  if (fs.existsSync(png)) return png;
  const result = Bun.spawnSync([
    "magick",
    "-size",
    `${viewport.width}x${viewport.height}`,
    "xc:white",
    png,
  ]);
  if (result.exitCode !== 0)
    throw new Error(`failed to create ${viewport.width}x${viewport.height} PNG`);
  return png;
}

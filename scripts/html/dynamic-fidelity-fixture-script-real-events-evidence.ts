import { createHash } from "node:crypto";
import fs from "node:fs";
import {
  CORETEXT_TEST_AXIS_DEFAULT,
  CORETEXT_TEST_AXIS_ID,
  CORETEXT_TEST_AXIS_MAXIMUM,
  CORETEXT_TEST_AXIS_MINIMUM,
} from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export function scriptRealEventsEvidence(
  fixture: string,
  expectedState: JsonValue,
  includeContentHeight: boolean,
): { initial: JsonValue; shifted: JsonValue; evidence: Record<string, JsonValue> } {
  const initial = { result: "", key: "" };
  const shifted = { result: "", key: "Shift" };
  const pointerTrace = (targetNodeId: number, base: number): JsonValue[] =>
    ["move", "down", "up"].map((kind, index) => {
      const frame = (generation: number): Record<string, JsonValue> => ({
        generation,
        scrollY: 0,
        ...(includeContentHeight ? { contentHeight: 900 } : {}),
      });
      return {
        kind,
        targetNodeId,
        x: base,
        y: base,
        preFrame: frame(1 + index),
        postFrame: frame(2 + index),
      };
    });
  const evidence: Record<string, JsonValue> = {
    schema: "krr-html84-operation-evidence-v1",
    kind: "script-real-events",
    status: "observed",
    sourceSha256Before: sha256File(fixture),
    sourceSha256After: sha256File(fixture),
    preFrame: { generation: 1, scrollY: 0 },
    postFrame: { generation: 8, scrollY: 0 },
    target: { selector: "#field", nodeId: 2, visible: true },
    state: { before: initial, after: expectedState },
    steps: [
      ...pointerTrace(2, 20),
      { kind: "text", targetNodeId: 2, text: "入力", stateBefore: initial, stateAfter: initial },
      {
        kind: "key_down",
        targetNodeId: 2,
        key: "Shift",
        stateBefore: initial,
        stateAfter: shifted,
      },
      {
        kind: "key_up",
        targetNodeId: 2,
        key: "Shift",
        stateBefore: shifted,
        stateAfter: shifted,
      },
      ...pointerTrace(4, 40),
    ],
    delivery: "session-load",
    events: [
      {
        type: "focus",
        targetNodeId: 2,
        focused: true,
        stateBefore: initial,
        stateAfter: initial,
      },
      { type: "input", targetNodeId: 2, stateBefore: initial, stateAfter: initial },
      {
        type: "keydown",
        targetNodeId: 2,
        key: "Shift",
        stateBefore: initial,
        stateAfter: shifted,
      },
      { type: "keyup", targetNodeId: 2, key: "Shift", stateBefore: shifted, stateAfter: shifted },
      { type: "click", targetNodeId: 4, stateBefore: shifted, stateAfter: expectedState },
      { type: "submit", targetNodeId: 3, stateBefore: shifted, stateAfter: expectedState },
    ],
  };
  return { initial, shifted, evidence };
}
type CoreTextTestFace = Record<string, JsonValue> & { coreTextDescriptor?: JsonValue };
export function coreTextFace(
  fontPath: string,
  postScriptName = "Fixture-Regular",
): CoreTextTestFace {
  const canonicalPath = fs.realpathSync(fontPath);
  return {
    family: "Fixture Sans",
    scope: "capture",
    source: "CoreText physical descriptor",
    filePath: canonicalPath,
    fileSha256: createHash("sha256").update(fs.readFileSync(fontPath)).digest("hex"),
    faceIndex: 0,
    selected: true,
    fileBytesVerified: true,
    coreTextDescriptor: {
      urlPath: canonicalPath,
      postScriptName,
      variationAxes: [
        {
          identifier: CORETEXT_TEST_AXIS_ID,
          minimumValue: CORETEXT_TEST_AXIS_MINIMUM,
          maximumValue: CORETEXT_TEST_AXIS_MAXIMUM,
          defaultValue: CORETEXT_TEST_AXIS_DEFAULT,
        },
      ],
      variationCoordinates: [
        { identifier: CORETEXT_TEST_AXIS_ID, value: CORETEXT_TEST_AXIS_DEFAULT },
      ],
    },
  };
}

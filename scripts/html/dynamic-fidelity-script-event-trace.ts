import { assertOnlyKeys } from "./dynamic-fidelity-capture-krr-state";
import { assertDetailedPointerTrace } from "./dynamic-fidelity-navigation-link";
import {
  positiveInteger,
  requireJsonArray,
  requireJsonRecord,
  stableJson,
} from "./dynamic-fidelity-stable-json";
import type { JsonValue } from "./dynamic-state";
export function assertScriptEventTrace(
  evidence: Record<string, JsonValue>,
  operationState: Record<string, JsonValue>,
  reportState: JsonValue | undefined,
  expectedState: JsonValue | undefined,
): void {
  if (evidence.delivery !== "session-load")
    throw new Error("Script event operation does not prove a fresh session load");
  assertOnlyKeys(
    evidence,
    [
      "schema",
      "kind",
      "status",
      "sourceSha256Before",
      "sourceSha256After",
      "preFrame",
      "postFrame",
      "target",
      "state",
      "steps",
      "delivery",
      "events",
    ],
    "script event operation evidence",
  );
  if (evidence.status !== "observed")
    throw new Error("Script event operation evidence must be observed");
  const events = requireJsonArray(evidence.events, "script event trace");
  const steps = requireJsonArray(evidence.steps, "script event operation steps");
  if (events.length !== 6 || steps.length !== 9)
    throw new Error("Script event trace must contain six events and nine actual input steps");
  const focus = requireJsonRecord(events[0], "focus event");
  const input = requireJsonRecord(events[1], "input event");
  const keydown = requireJsonRecord(events[2], "keydown event");
  const keyup = requireJsonRecord(events[3], "keyup event");
  const click = requireJsonRecord(events[4], "click event");
  const submit = requireJsonRecord(events[5], "submit event");
  const expectedTypes = ["focus", "input", "keydown", "keyup", "click", "submit"];
  const orderedEvents = [focus, input, keydown, keyup, click, submit];
  if (
    orderedEvents.some(
      (event, index) => event.type !== expectedTypes[index] || !positiveInteger(event.targetNodeId),
    )
  )
    throw new Error("Script events are missing, reordered, or lack actual target ids");
  const fieldMove = requireJsonRecord(steps[0], "first focus pointer step");
  const textStep = steps[3];
  const keyDownStep = steps[4];
  const keyUpStep = steps[5];
  const submitMove = requireJsonRecord(steps[6], "first submit pointer step");
  const focusPointer = steps.slice(0, 3);
  const submitPointer = steps.slice(6, 9);
  assertDetailedPointerTrace(focusPointer);
  assertDetailedPointerTrace(submitPointer);
  const fieldTarget = requireJsonRecord(fieldMove, "focus pointer target").targetNodeId;
  const submitTarget = requireJsonRecord(submitMove, "submit pointer target").targetNodeId;
  if (
    focus.targetNodeId !== fieldTarget ||
    input.targetNodeId !== fieldTarget ||
    keydown.targetNodeId !== fieldTarget ||
    keyup.targetNodeId !== fieldTarget ||
    click.targetNodeId !== submitTarget ||
    submit.targetNodeId === submitTarget
  )
    throw new Error("Script event targets differ from actual input and submit dispatches");
  assertOnlyKeys(
    focus,
    ["type", "targetNodeId", "focused", "stateBefore", "stateAfter"],
    "focus event",
  );
  assertOnlyKeys(input, ["type", "targetNodeId", "stateBefore", "stateAfter"], "input event");
  assertOnlyKeys(
    keydown,
    ["type", "targetNodeId", "key", "stateBefore", "stateAfter"],
    "keydown event",
  );
  assertOnlyKeys(
    keyup,
    ["type", "targetNodeId", "key", "stateBefore", "stateAfter"],
    "keyup event",
  );
  assertOnlyKeys(click, ["type", "targetNodeId", "stateBefore", "stateAfter"], "click event");
  assertOnlyKeys(submit, ["type", "targetNodeId", "stateBefore", "stateAfter"], "submit event");
  if (focus.focused !== true || keydown.key !== "Shift" || keyup.key !== "Shift")
    throw new Error("Script focus/key event evidence differs from the dispatched actions");
  const text = requireJsonRecord(textStep, "text dispatch step");
  const down = requireJsonRecord(keyDownStep, "key-down dispatch step");
  const up = requireJsonRecord(keyUpStep, "key-up dispatch step");
  assertOnlyKeys(
    text,
    ["kind", "targetNodeId", "text", "stateBefore", "stateAfter"],
    "text dispatch",
  );
  assertOnlyKeys(
    down,
    ["kind", "targetNodeId", "key", "stateBefore", "stateAfter"],
    "key-down dispatch",
  );
  assertOnlyKeys(
    up,
    ["kind", "targetNodeId", "key", "stateBefore", "stateAfter"],
    "key-up dispatch",
  );
  if (
    text.kind !== "text" ||
    text.targetNodeId !== fieldTarget ||
    text.text !== "入力" ||
    down.kind !== "key_down" ||
    down.targetNodeId !== fieldTarget ||
    down.key !== "Shift" ||
    up.kind !== "key_up" ||
    up.targetNodeId !== fieldTarget ||
    up.key !== "Shift"
  )
    throw new Error("Script operation steps do not match the real text and key dispatches");
  const statePairs: Array<[JsonValue | undefined, JsonValue | undefined]> = [
    [focus.stateAfter, input.stateBefore],
    [input.stateBefore, text.stateBefore],
    [input.stateAfter, text.stateAfter],
    [input.stateAfter, keydown.stateBefore],
    [keydown.stateBefore, down.stateBefore],
    [keydown.stateAfter, down.stateAfter],
    [keydown.stateAfter, keyup.stateBefore],
    [keyup.stateBefore, up.stateBefore],
    [keyup.stateAfter, up.stateAfter],
    [keyup.stateAfter, click.stateBefore],
    [click.stateBefore, submit.stateBefore],
    [click.stateAfter, submit.stateAfter],
    [operationState.before, focus.stateBefore],
    [operationState.after, reportState],
    [reportState, expectedState],
    [submit.stateAfter, expectedState],
  ];
  if (
    expectedState === undefined ||
    reportState === undefined ||
    statePairs.some(
      ([left, right]) =>
        left === undefined || right === undefined || stableJson(left) !== stableJson(right),
    )
  )
    throw new Error("Script event states are not consistently bound to actions and fixture output");
}

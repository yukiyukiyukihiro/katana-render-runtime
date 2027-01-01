import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
import {
  type JsonObject,
  navigationLinkFixtures,
  scriptRealEventRecords,
  scriptRealEventSteps,
} from "./stage-score-suite-fixture-navigation-link-fixtures";
export function operationFixture(
  kind: string,
  selector: string | undefined,
  sourceSha: string,
  png: string,
  index: number,
  temporary: string,
  viewportHeight: number,
): JsonObject {
  const before: JsonValue = { value: index };
  const after: JsonValue = { value: index + 1 };
  const target = { selector: selector ?? "#state", nodeId: 1, visible: true };
  const base: JsonObject = {
    schema: "krr-html84-operation-evidence-v1",
    kind,
    status: "observed",
    sourceSha256Before: sourceSha,
    sourceSha256After: sourceSha,
    preFrame: { generation: 1, scrollY: 0 },
    postFrame: { generation: 2, scrollY: 0 },
    target,
    state: { before, after },
  };
  const pointerSteps = ["move", "down", "up"].map((step) => ({
    kind: step,
    targetNodeId: 1,
    x: 4,
    y: 5,
  }));
  if (["load-and-observe-target", "script-load-observe"].includes(kind))
    return { ...base, delivery: "session-load" };
  if (["input-state-empty", "input-state-disabled-observe"].includes(kind))
    return { ...base, steps: [] };
  if (["input-state-filled-save", "input-state-selected", "input-state-expanded"].includes(kind))
    return { ...base, steps: pointerSteps };
  if (kind === "input-state-focus-visible-tab")
    return { ...base, steps: [{ kind: "key", key: "Tab", targetNodeId: 1 }] };
  if (kind === "navigation-pointer-click")
    return { ...base, steps: pointerSteps, hashBefore: "", hashAfter: "#a", destination: "#a" };
  if (kind === "navigation-all-pointer-clicks") {
    const navigation = navigationLinkFixtures(temporary, png, sourceSha, index, viewportHeight);
    const finalLink = navigation.links.at(-1);
    if (!finalLink) throw new Error("missing all-TOC navigation link fixture");
    return {
      ...base,
      preFrame: { generation: 1, scrollY: 0 },
      postFrame: { generation: finalLink.frame.generation, scrollY: finalLink.scrollY },
      target: { selector: selector ?? "#state", nodeId: navigation.targetNodeId, visible: true },
      state: { before: { tag: "A", text: "目次" }, after: { tag: "A", text: "目次" } },
      steps: navigation.links.flatMap((link) => link.pointerTrace),
      delivery: "session-load",
      links: navigation.links,
    };
  }
  if (kind === "script-real-events") return scriptRealEventsFixture(sourceSha, selector);
  if (kind === "script-await-timer-microtask") return settledTimerFixture(base);
  if (kind === "script-await-mutation-delivery") return settledObserverFixture(base);
  if (kind === "script-await-resource-font") return settledResourceFixture(base);
  if (["load-and-observe-target", "script-load-observe"].includes(kind))
    return { ...base, delivery: "session-load" };
  throw new Error(`missing test operation fixture ${kind}`);
}
function settledTimerFixture(base: JsonObject): JsonObject {
  const state = readExpectedState(
    path.resolve("tests/fixtures/html/aspects/script-async.html"),
    "expected-state",
  );
  return {
    ...base,
    state: { before: state, after: state },
    steps: [
      {
        kind: "host-time-advance",
        elapsedMs: 0,
        timerRan: false,
        microtaskCheckpoint: "runtime-advance-timers",
        stateBefore: state,
        stateAfter: state,
        fixtureStateVerified: true,
      },
    ],
    delivery: "session-load-settled",
  };
}
function settledObserverFixture(base: JsonObject): JsonObject {
  const state = readExpectedState(
    path.resolve("tests/fixtures/html/aspects/script-observers.html"),
    "expected-state",
  );
  return {
    ...base,
    state: { before: state, after: state },
    steps: [{ kind: "session-load-settled-observer-state", stateBefore: state, stateAfter: state }],
    delivery: "session-load-settled",
  };
}
function settledResourceFixture(base: JsonObject): JsonObject {
  const state = readExpectedState(
    path.resolve("tests/fixtures/html/aspects/script-resources.html"),
    "expected-state",
  );
  return {
    ...base,
    state: { before: state, after: state },
    steps: [{ kind: "session-load-settled-resource-state", stateBefore: state, stateAfter: state }],
    delivery: "session-load-settled",
  };
}
function scriptRealEventsFixture(sourceSha: string, selector: string | undefined): JsonObject {
  const initial = { result: "", key: "" };
  const shifted = { result: "", key: "Shift" };
  const expected = readExpectedState(
    path.resolve("tests/fixtures/html/aspects/script-events.html"),
  );
  return {
    schema: "krr-html84-operation-evidence-v1",
    kind: "script-real-events",
    status: "observed",
    sourceSha256Before: sourceSha,
    sourceSha256After: sourceSha,
    preFrame: { generation: 1, scrollY: 0 },
    postFrame: { generation: 10, scrollY: 0 },
    target: { selector: selector ?? "#field", nodeId: 2, visible: true },
    state: { before: initial, after: expected },
    steps: scriptRealEventSteps(initial, shifted),
    delivery: "session-load",
    events: scriptRealEventRecords(initial, shifted, expected),
  };
}

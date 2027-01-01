import path from "node:path";
import { assertOnlyKeys } from "./dynamic-fidelity-capture-krr-state";
import {
  requireJsonArray,
  requireJsonRecord,
  requireJsonValue,
  stableJson,
} from "./dynamic-fidelity-stable-json";
import type { JsonValue } from "./dynamic-state";
import { loadFeatureCatalog, readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";

function readExpectedAsyncState(sourceSha256: string | undefined): JsonValue {
  const entry = loadFeatureCatalog().scriptCases.find((candidate) => candidate.id === "async");
  if (
    entry === undefined ||
    entry.fixture !== "aspects/script-async.html" ||
    entry.expectedStateId !== "expected-state"
  )
    throw new Error("Timer settlement does not match the async fixture contract");
  const fixture = path.resolve("tests/fixtures/html", entry.fixture);
  if (sourceSha256 === undefined || sha256File(fixture) !== sourceSha256)
    throw new Error("Async fixture changed before its expected state was read");
  return readExpectedState(fixture, entry.expectedStateId);
}
export function assertAsyncTimerEvidence(
  evidence: Record<string, JsonValue>,
  state: Record<string, JsonValue>,
  reportState: JsonValue | undefined,
  sourceSha256: string | undefined,
): void {
  if (evidence.delivery === "timer-and-microtask") {
    assertDeliveredTransition(evidence, state, "timer-and-microtask");
    return;
  }
  if (evidence.delivery !== "session-load-settled") {
    throw new Error("Timer operation lacks an observed delivery or startup settlement");
  }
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
    ],
    "async settled operation evidence",
  );
  if (evidence.status !== "observed")
    throw new Error("Async startup settlement evidence is not observed");
  assertOnlyKeys(state, ["before", "after"], "async settled operation state");
  const steps = requireJsonArray(evidence.steps, "async settled operation steps");
  if (steps.length !== 1) throw new Error("Async startup settlement needs one host advance step");
  const step = requireJsonRecord(steps[0], "async host advance step");
  assertOnlyKeys(
    step,
    [
      "kind",
      "elapsedMs",
      "timerRan",
      "microtaskCheckpoint",
      "stateBefore",
      "stateAfter",
      "fixtureStateVerified",
    ],
    "async host advance step",
  );
  if (
    step.kind !== "host-time-advance" ||
    step.elapsedMs !== 0 ||
    step.timerRan !== false ||
    step.microtaskCheckpoint !== "runtime-advance-timers" ||
    step.fixtureStateVerified !== true
  )
    throw new Error("Async startup settlement lacks the exact verified host advance");
  const expected = stableJson(readExpectedAsyncState(sourceSha256));
  for (const [name, value] of [
    ["operation state before", state.before],
    ["operation state after", state.after],
    ["host state before", step.stateBefore],
    ["host state after", step.stateAfter],
    ["report state", reportState],
  ] as const) {
    if (value === undefined || stableJson(value) !== expected)
      throw new Error(`Async startup settlement ${name} differs from fixture state`);
  }
}
export function assertDeliveredTransition(
  evidence: Record<string, JsonValue>,
  state: Record<string, JsonValue>,
  delivery: string,
): void {
  if (
    evidence.delivery !== delivery ||
    stableJson(requireJsonValue(state.before, "state before")) ===
      stableJson(requireJsonValue(state.after, "state after"))
  )
    throw new Error(`${delivery} operation did not prove a state transition`);
}

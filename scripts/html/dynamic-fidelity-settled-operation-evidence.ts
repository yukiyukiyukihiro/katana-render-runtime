import { assertOnlyKeys } from "./dynamic-fidelity-capture-krr-state";
import { requireJsonArray, requireJsonRecord, stableJson } from "./dynamic-fidelity-stable-json";
import { assertDeliveredTransition } from "./dynamic-fidelity-timer-evidence";
import type { JsonValue } from "./dynamic-state";
export function assertMutationDeliveryEvidence(
  evidence: Record<string, JsonValue>,
  state: Record<string, JsonValue>,
  expectedObserverLog: JsonValue | undefined,
  reportState: JsonValue | undefined,
): void {
  if (evidence.delivery === "mutation-observer") {
    assertDeliveredTransition(evidence, state, "mutation-observer");
    return;
  }
  assertSettledOperationEvidence(
    evidence,
    state,
    expectedObserverLog,
    reportState,
    "session-load-settled-observer-state",
    "Mutation",
  );
}
export function assertSettledOperationEvidence(
  evidence: Record<string, JsonValue>,
  state: Record<string, JsonValue>,
  expectedState: JsonValue | undefined,
  reportState: JsonValue | undefined,
  stepKind: string,
  operationName: string,
): void {
  if (evidence.delivery !== "session-load-settled")
    throw new Error(`${operationName} delivery lacks an observed fresh-load settlement`);
  if (expectedState === undefined || reportState === undefined)
    throw new Error(`${operationName} delivery is missing its fixture and report state bindings`);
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
      "status",
    ],
    "settled operation evidence",
  );
  if (evidence.status !== "observed")
    throw new Error(`${operationName} settled operation evidence is not observed`);
  assertOnlyKeys(state, ["before", "after"], "settled operation state");
  const steps = requireJsonArray(evidence.steps, "settled operation steps");
  if (steps.length !== 1) throw new Error("Fresh-load settled evidence needs one producer step");
  const step = requireJsonRecord(steps[0], "settled operation step");
  assertOnlyKeys(step, ["kind", "stateBefore", "stateAfter"], "settled producer step");
  if (step.kind !== stepKind)
    throw new Error(`${operationName} evidence has the wrong fresh-load producer step`);
  const expected = stableJson(expectedState);
  for (const [name, value] of [
    ["operation state before", state.before],
    ["operation state after", state.after],
    ["producer state before", step.stateBefore],
    ["producer state after", step.stateAfter],
    ["raw report state", reportState],
  ] as const) {
    if (value === undefined || stableJson(value) !== expected)
      throw new Error(`Settled ${operationName.toLowerCase()} ${name} differs from fixture state`);
  }
}

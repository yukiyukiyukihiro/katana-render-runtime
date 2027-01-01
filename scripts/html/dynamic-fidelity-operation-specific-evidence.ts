import { isJsonRecord } from "./dynamic-fidelity-capture-krr-state";
import { assertAllNavigationCaptures } from "./dynamic-fidelity-navigation-captures";
import { assertScriptEventTrace } from "./dynamic-fidelity-script-event-trace";
import {
  assertMutationDeliveryEvidence,
  assertSettledOperationEvidence,
} from "./dynamic-fidelity-settled-operation-evidence";
import {
  assertPointerTrace,
  nonNegativeNumber,
  positiveInteger,
  requireJsonArray,
  requireJsonRecord,
  requireJsonValue,
  stableJson,
} from "./dynamic-fidelity-stable-json";
import { assertAsyncTimerEvidence } from "./dynamic-fidelity-timer-evidence";
import type { JsonValue } from "./dynamic-state";
export function assertOperationEvidence(
  operationKind: string,
  evidence: Record<string, JsonValue>,
  targetSelector?: string,
  sourceSha256?: string,
  expectedObserverLog?: JsonValue,
  reportState?: JsonValue,
  expectedEventState?: JsonValue,
  expectedResourceState?: JsonValue,
  expectedOperationSha256?: string,
): void {
  if (
    evidence.schema !== "krr-html84-operation-evidence-v1" ||
    evidence.kind !== operationKind ||
    evidence.sourceSha256Before !== sourceSha256 ||
    evidence.sourceSha256After !== sourceSha256
  )
    throw new Error(`Operation evidence does not prove ${operationKind}`);
  const target = requireJsonRecord(evidence.target, "operation target");
  if (
    target.visible !== true ||
    !positiveInteger(target.nodeId) ||
    (targetSelector !== undefined && target.selector !== targetSelector)
  )
    throw new Error(`Operation target differs from catalog: ${targetSelector}`);
  const preFrame = requireJsonRecord(evidence.preFrame, "pre-operation frame");
  const postFrame = requireJsonRecord(evidence.postFrame, "post-operation frame");
  if (
    !positiveInteger(preFrame.generation) ||
    !positiveInteger(postFrame.generation) ||
    !nonNegativeNumber(preFrame.scrollY) ||
    !nonNegativeNumber(postFrame.scrollY)
  )
    throw new Error("Operation frame trace is incomplete");
  const beforeAfter = requireJsonRecord(evidence.state, "operation state transition");
  if (beforeAfter.before === undefined || beforeAfter.after === undefined)
    throw new Error("Operation state transition is missing actual before/after state");
  assertOperationSpecificEvidence(
    operationKind,
    evidence,
    beforeAfter,
    expectedObserverLog,
    reportState,
    expectedEventState,
    expectedResourceState,
    expectedOperationSha256,
  );
}
function assertOperationSpecificEvidence(
  operationKind: string,
  evidence: Record<string, JsonValue>,
  state: Record<string, JsonValue>,
  expectedObserverLog?: JsonValue,
  reportState?: JsonValue,
  expectedEventState?: JsonValue,
  expectedResourceState?: JsonValue,
  sourceSha256?: string,
): void {
  switch (operationKind) {
    case "load-and-observe-target":
    case "script-load-observe":
      if (evidence.delivery !== "session-load")
        throw new Error("Load operation did not prove a fresh session load");
      return;
    case "input-state-empty":
    case "input-state-disabled-observe":
      if (requireJsonArray(evidence.steps, "operation steps").length !== 0)
        throw new Error("Observation-only input state dispatched an action");
      return;
    case "input-state-focus-visible-tab":
      if (
        !requireJsonArray(evidence.steps, "operation steps").some(
          (step) =>
            isJsonRecord(step) &&
            step.kind === "key" &&
            step.key === "Tab" &&
            positiveInteger(step.targetNodeId),
        )
      )
        throw new Error("Tab operation trace is missing the actual key dispatch");
      return;
    case "input-state-filled-save":
    case "input-state-selected":
    case "input-state-expanded":
      assertPointerTrace(requireJsonArray(evidence.steps, "operation steps"));
      if (
        stableJson(requireJsonValue(state.before, "state before")) ===
        stableJson(requireJsonValue(state.after, "state after"))
      )
        throw new Error("Input operation did not prove an actual state transition");
      return;
    case "navigation-pointer-click":
      assertPointerTrace(requireJsonArray(evidence.steps, "operation steps"));
      if (
        typeof evidence.hashBefore !== "string" ||
        typeof evidence.hashAfter !== "string" ||
        evidence.hashAfter === evidence.hashBefore ||
        evidence.destination !== evidence.hashAfter
      )
        throw new Error("Navigation operation did not prove the requested hash transition");
      return;
    case "navigation-all-pointer-clicks":
      assertAllNavigationCaptures(
        evidence,
        requireJsonArray(evidence.steps, "operation steps"),
        sourceSha256,
      );
      return;
    case "script-real-events":
      assertScriptEventTrace(evidence, state, reportState, expectedEventState);
      return;
    case "script-await-timer-microtask":
      assertAsyncTimerEvidence(evidence, state, reportState, sourceSha256);
      return;
    case "script-await-mutation-delivery":
      assertMutationDeliveryEvidence(evidence, state, expectedObserverLog, reportState);
      return;
    case "script-await-resource-font":
      assertSettledOperationEvidence(
        evidence,
        state,
        expectedResourceState,
        reportState,
        "session-load-settled-resource-state",
        "Resource/font",
      );
      return;
    default:
      throw new Error(`Unsupported finite operation: ${operationKind}`);
  }
}

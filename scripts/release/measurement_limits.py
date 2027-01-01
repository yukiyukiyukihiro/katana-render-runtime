from __future__ import annotations

import time
from typing import Literal
from collections.abc import Sequence
import verify_html_performance_evidence as gate
import html_performance_memory_policy as memory_policy


MeasurementRole = Literal["tool-query", "metadata", "preflight", "build", "worker"]
# 軽いquery、graph解決、同期検査、release build、単一workerに別の停止上限を置く。
MEASUREMENT_LIMITS: dict[MeasurementRole, float] = {
    "tool-query": 30, "metadata": 120, "preflight": 120, "build": 1800, "worker": 60,
}
MEASUREMENT_CLEANUP_SECONDS = 10.0
MEASUREMENT_TERM_SECONDS = 2.0
MAX_WORKER_ATTEMPTS = 3
MAX_WORKER_LOAD = 0.25
# 作業上限は新規worker起動だけを制限し、終了コンテキスト保存用の外側余裕は残す。
BATCH_WORK_BUDGET_SECONDS = 1_200.0


class BatchBudgetExhausted(RuntimeError):
    """A bounded batch stopped before starting another measurement process."""


def _batch_policy_accepted(
    batch_failure: BaseException | None,
    results: Sequence[gate.JsonObject],
    resumed_policy_accepted: bool,
) -> bool:
    if batch_failure is not None and not isinstance(batch_failure, BatchBudgetExhausted):
        return False
    if not resumed_policy_accepted:
        return False
    non_comparable_ids: set[str] = set()
    for result in results:
        policy = gate._object(result.get("policy"), "condition policy")
        saved_memory = result.get("memoryPolicy")
        if saved_memory is not None:
            memory = gate._object(saved_memory, "memory policy")
            retention = gate._object(memory.get("retention"), "retention policy")
            if (memory.get("version") not in memory_policy.SUPPORTED_POLICY_VERSIONS
                    or retention.get("retention_allowed") is not True
                    or (result.get("comparisonStatus") == "paired"
                        and memory.get("policyPass") is not True)):
                return False
        if result.get("comparisonStatus") == "nonComparable":
            condition_id = gate._text(policy.get("conditionId"),
                                      "non-comparable condition id")
            fragment = gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES.get(condition_id)
            if (fragment is None or policy.get("fragment") != fragment
                    or policy.get("status") != "nonComparable"
                    or policy.get("policyPass") is not False
                    or policy.get("reason") != "known baseline fragment navigation refusal"
                    or policy.get("candidateOperationalPass") is not True
                    or type(policy.get("candidateSamples")) is not int
                    or policy.get("candidateSamples") != 25
                    or type(policy.get("phaseRecords")) is not int
                    or policy.get("phaseRecords") != len(gate.PHASES) * 25
                    or condition_id in non_comparable_ids):
                return False
            non_comparable_ids.add(condition_id)
            continue
        if (result.get("comparisonStatus") != "paired" or policy.get("status") is not None
                or (saved_memory is None and policy.get("policyPass") is not True)):
            return False
    if len(results) == 84:
        return (not non_comparable_ids
                or non_comparable_ids == set(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES))
    return len(non_comparable_ids) <= len(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES)


def _require_batch_budget(deadline: float | None) -> None:
    if deadline is not None and time.monotonic() >= deadline:
        raise BatchBudgetExhausted("bounded HTML performance batch budget exhausted")

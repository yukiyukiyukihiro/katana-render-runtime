from __future__ import annotations
from collections.abc import Sequence
import html_performance_memory_policy as policy


def _series(value: float) -> list[float]:
    return [value] * policy.SAMPLE_COUNT


def _legacy_peak(baseline: Sequence[float], candidate: Sequence[float],
                 original: Sequence[float], elapsed: Sequence[float]) -> policy.PeakPhaseResult:
    return policy.evaluate_peak_phase(baseline, candidate, original, elapsed,
                                      policy_version=policy.LEGACY_POLICY_VERSION)


def _legacy_retention(values: Sequence[float]) -> policy.RetentionResult:
    return policy.evaluate_retention(values, policy_version=policy.LEGACY_POLICY_VERSION)

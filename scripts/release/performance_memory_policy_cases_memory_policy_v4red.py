from __future__ import annotations
import unittest
import html_performance_memory_policy as policy
from performance_memory_policy_cases_support import _series


class MemoryPolicyV4RedCases(unittest.TestCase):
    def test_default_policy_accepts_bounded_temporary_tail(self) -> None:
        baseline = _series(50 * policy.MIB)
        candidate = baseline.copy()
        candidate[-4:] = [baseline[0] + 3 * policy.MIB] * 4
        self.assertTrue(policy.evaluate_peak_phase(
            baseline, candidate, _series(20), _series(20)).peak_allowed)

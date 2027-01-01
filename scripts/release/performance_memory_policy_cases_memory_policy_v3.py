from __future__ import annotations
import unittest
import html_performance_memory_policy as policy
from performance_memory_policy_cases_support import _series


class MemoryPolicyV3Cases(unittest.TestCase):
    def test_v3_accepts_bounded_observed_retention_steps(self) -> None:
        cases = [
            [49_905_664] * 6 + [50_823_168] * 19,
            [44_875_776] * 22 + [49_184_768] * 3,
            [49_872_896] * 14 + [57_376_768] * 11,
        ]
        for values in cases:
            with self.subTest(first=values[0]):
                self.assertTrue(policy.evaluate_retention(values, policy_version=policy.PREVIOUS_POLICY_VERSION).retention_allowed)
        for values in cases[1:]:
            with self.subTest(first=values[0]):
                self.assertFalse(policy.evaluate_retention(values, policy_version="html-memory-v2").retention_allowed)

    def test_v3_accepts_isolated_bounded_peak_without_speedup(self) -> None:
        baseline = [50_003_968.0] * 24 + [51_920_896.0]
        candidate = [50_085_888.0] * 24 + [53_985_280.0]
        arguments = (baseline, candidate, _series(20), _series(20))
        self.assertFalse(policy.evaluate_peak_phase(*arguments, policy_version="html-memory-v2").peak_allowed)
        self.assertTrue(policy.evaluate_peak_phase(*arguments, policy_version=policy.PREVIOUS_POLICY_VERSION).peak_allowed)

    def test_v3_rejects_growth_bad_time_and_peak_bounds(self) -> None:
        sustained = [100 * policy.MIB + index * 10_000 for index in range(25)]
        self.assertFalse(policy.evaluate_retention(sustained, policy_version=policy.PREVIOUS_POLICY_VERSION).retention_allowed)
        for base, increase in ((100 * policy.MIB, 8 * policy.MIB + 1),
                               (20 * policy.MIB, 5 * policy.MIB + 1)):
            candidate = _series(base)
            candidate[-1] += increase
            with self.subTest(base=base):
                self.assertFalse(policy.evaluate_peak_phase(
                    _series(base), candidate, _series(20), _series(20),
                    policy_version=policy.PREVIOUS_POLICY_VERSION,
                ).peak_allowed)
        self.assertFalse(policy.evaluate_peak_phase(
            _series(100 * policy.MIB), _series(100 * policy.MIB), _series(20), _series(25),
            policy_version=policy.PREVIOUS_POLICY_VERSION,
        ).peak_allowed)

    def test_v3_central_increase_requires_speedup_and_retention_limits_both_bounds(self) -> None:
        base = 40 * policy.MIB
        for elapsed, expected in ((20, False), (19, False), (18, True)):
            with self.subTest(elapsed=elapsed):
                result = policy.evaluate_peak_phase(
                    _series(base), _series(base + 2 * policy.MIB), _series(20), _series(elapsed),
                    policy_version=policy.PREVIOUS_POLICY_VERSION,
                )
                self.assertEqual(result.peak_allowed, expected)
        for start, increase in ((20 * policy.MIB, 5 * policy.MIB),
                                (40 * policy.MIB, 8 * policy.MIB)):
            with self.subTest(start=start):
                self.assertTrue(policy.evaluate_retention(
                    [start] * 15 + [start + increase] * 10,
                    policy_version=policy.PREVIOUS_POLICY_VERSION,
                ).retention_allowed)
                self.assertFalse(policy.evaluate_retention(
                    [start] * 15 + [start + increase + 1] * 10,
                    policy_version=policy.PREVIOUS_POLICY_VERSION,
                ).retention_allowed)

    def test_unknown_policy_version_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            policy.evaluate_retention(_series(100), policy_version="unknown")
        with self.assertRaises(ValueError):
            policy.evaluate_peak_phase(_series(100), _series(100), _series(1), _series(1),
                                       policy_version="unknown")

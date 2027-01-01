from __future__ import annotations
import unittest
import html_performance_memory_policy as policy
from performance_memory_policy_cases_support import _series


class MemoryPolicyV4Cases(unittest.TestCase):
    def test_tail_is_bounded_separately_from_median(self) -> None:
        baseline = _series(50 * policy.MIB)
        cases = ((8 * policy.MIB, False, True),
                 (8 * policy.MIB + 1, False, False))
        for increase, v3_allowed, v4_allowed in cases:
            candidate = baseline.copy()
            candidate[-4:] = [baseline[0] + increase] * 4
            with self.subTest(increase=increase):
                args = (baseline, candidate, _series(20), _series(20))
                self.assertFalse(policy.evaluate_peak_phase(
                    *args, policy_version=policy.LEGACY_POLICY_VERSION).peak_allowed)
                self.assertEqual(policy.evaluate_peak_phase(
                    *args, policy_version=policy.PREVIOUS_POLICY_VERSION).peak_allowed, v3_allowed)
                self.assertEqual(policy.evaluate_peak_phase(*args).peak_allowed, v4_allowed)

    def test_v4_rejects_tail_above_relative_limit(self) -> None:
        baseline = _series(20 * policy.MIB)
        candidate = baseline.copy()
        candidate[-4:] = [baseline[0] + 5 * policy.MIB + 1] * 4
        self.assertFalse(policy.evaluate_peak_phase(
            baseline, candidate, _series(20), _series(20)).peak_allowed)

    def test_v4_median_small_bounds_are_inclusive(self) -> None:
        cases = ((50 * policy.MIB, policy.MIB), (10 * policy.MIB, policy.MIB // 2))
        for baseline, limit in cases:
            for offset, accepted in ((0, True), (1, False)):
                with self.subTest(baseline=baseline, offset=offset):
                    self.assertEqual(policy.evaluate_peak_phase(
                        _series(baseline), _series(baseline + limit + offset),
                        _series(20), _series(20)).peak_allowed, accepted)

    def test_v4_retains_speed_and_sustained_growth_requirements(self) -> None:
        base = 40 * policy.MIB
        for elapsed, accepted in ((20, False), (19, False), (18, True)):
            with self.subTest(elapsed=elapsed):
                self.assertEqual(policy.evaluate_peak_phase(
                    _series(base), _series(base + 2 * policy.MIB), _series(20),
                    _series(elapsed)).peak_allowed, accepted)
        self.assertFalse(policy.evaluate_peak_phase(
            _series(base), _series(base), _series(20), _series(25)).peak_allowed)
        self.assertFalse(policy.evaluate_retention(
            [100 * policy.MIB + index * 10_000 for index in range(25)]).retention_allowed)

    def test_v3_and_v4_retention_remain_equal_except_version(self) -> None:
        from dataclasses import asdict

        values = [44_875_776] * 22 + [49_184_768] * 3
        previous = asdict(policy.evaluate_retention(values, policy_version=policy.PREVIOUS_POLICY_VERSION))
        current = asdict(policy.evaluate_retention(values))
        self.assertEqual(previous.pop("version"), policy.PREVIOUS_POLICY_VERSION)
        self.assertEqual(current.pop("version"), policy.POLICY_VERSION)
        self.assertEqual(previous, current)

from __future__ import annotations
import unittest
from functools import cache
from unittest.mock import patch
import html_performance_paired_stats as paired_stats
import html_performance_promotion as promotion
import verify_html_performance_evidence as gate
from performance_promotion_cases_support import _grouped_samples, _measurement_fixture


class PromotionComparisonCases(unittest.TestCase):
    def test_v5_and_v6_no_scroll_require_proof_for_both_arms(self) -> None:
        for version in ("html-memory-v5", "html-memory-v6"):
            with self.subTest(version=version):
                bundle, result = _measurement_fixture(version)
                grouped = _grouped_samples(1.0, 100, 1.0, 100)
                viewport = {"width": 1280, "height": 900, "scale": 1}
                for arm in ("baseline", "candidate"):
                    for pair in range(5):
                        report = grouped[arm][pair]
                        for sample in gate._objects(report["samples"], "samples"):
                            sample["viewport"] = viewport
                            phases = gate._object(sample["phases"], "phases")
                            gate._object(phases["full_y"], "full-Y phase").update(
                                elapsed_ms=0.0005 if arm == "baseline" else 0.000583,
                                actual_bottom=True, scroll_steps=0, max_scroll=0, final_scroll_y=0,
                                max_frame_elapsed_ms=0,
                                frame={"viewport": viewport, "content_height": 900, "scroll_y": 0},
                            )
                with patch.object(gate, "_group_reports", return_value=grouped):
                    self.assertFalse(promotion._measure(bundle, result)[0])
                    first = gate._objects(grouped["candidate"][0]["samples"], "samples")[0]
                    first_phases = gate._object(first["phases"], "phases")
                    gate._object(first_phases["full_y"], "full-Y phase")["actual_bottom"] = False
                    with self.assertRaisesRegex(ValueError, "regression"):
                        promotion._measure(bundle, result)

    def test_equal_and_mixed_noise_are_not_improvements(self) -> None:
        baseline = [100.0] * 25
        noise = [99.0, 101.0] * 12 + [100.0]
        self.assertFalse(promotion._compare(baseline, baseline))
        self.assertFalse(promotion._compare(baseline, noise))

    def test_directional_improvement_and_regression_are_distinct(self) -> None:
        baseline = [100.0] * 25
        improved = [90.0] * 25
        self.assertTrue(promotion._compare(baseline, improved))
        with self.assertRaisesRegex(ValueError, "regression"):
            promotion._compare(improved, baseline)

    def test_v2_peak_and_time_use_their_respective_comparison_rules(self) -> None:
        original = paired_stats.evaluate_paired_regression

        @cache
        def paired(baseline: tuple[float, ...], candidate: tuple[float, ...]) -> object:
            return original(baseline, candidate)

        bundle, result = _measurement_fixture("html-memory-v2")
        cases = [(18.0, 102.0, False), (20.0, 90.0, True), (20.0, 102.0, False)]
        for elapsed, rss, improved in cases:
            grouped = _grouped_samples(20.0, 100, elapsed, int(rss))
            with self.subTest(elapsed=elapsed, rss=rss), \
                 patch.object(gate, "_group_reports", return_value=grouped), \
                 patch.object(paired_stats, "evaluate_paired_regression",
                              side_effect=lambda base, cand: paired(tuple(base), tuple(cand))):
                actual, _ = promotion._measure(bundle, result)
                self.assertEqual(actual, improved)
                if rss > 100:
                    with self.assertRaisesRegex(ValueError, "regression"):
                        promotion._measure(bundle, {key: value for key, value in result.items()
                                                    if key != "memoryPolicyVersion"})
        grouped = _grouped_samples(20.0, 100, 21.0, 100)
        with patch.object(gate, "_group_reports", return_value=grouped), \
             patch.object(paired_stats, "evaluate_paired_regression",
                          side_effect=lambda base, cand: paired(tuple(base), tuple(cand))):
            with self.assertRaisesRegex(ValueError, "regression"):
                promotion._measure(bundle, result)

    def test_peak_tradeoffs_never_promote_rss_growth(self) -> None:
        for version in ("html-memory-v2", "html-memory-v3", "html-memory-v4"):
            bundle, result = _measurement_fixture(version)
            cases = ((100.0, 110, False), (100.0, 90, True),
                     (90.0, 110, False), (90.0, 90, True))
            for candidate_time, candidate_rss, expected_improvement in cases:
                grouped = _grouped_samples(100.0, 100, candidate_time, candidate_rss)
                with self.subTest(version=version, candidate_time=candidate_time,
                                  candidate_rss=candidate_rss), \
                     patch.object(gate, "_group_reports", return_value=grouped):
                    improved, _ = promotion._measure(bundle, result)
                self.assertEqual(improved, expected_improvement)
            rss_growth = _grouped_samples(100.0, 100, 100.0, 110)
            time_improvement = _grouped_samples(100.0, 100, 90.0, 100)
            sequences = (
                ("early-rss-growth", [rss_growth] + [time_improvement] * 83),
                ("late-rss-growth", [time_improvement] * 83 + [rss_growth]),
            )
            for sequence, grouped_rows in sequences:
                with self.subTest(version=version, sequence=sequence), \
                     patch.object(gate, "_group_reports", side_effect=grouped_rows):
                    improved, _ = promotion._measure(bundle, result)
                self.assertFalse(improved)

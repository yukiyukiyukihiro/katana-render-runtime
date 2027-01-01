from __future__ import annotations
import json
import html_performance_memory_evidence as evidence
import html_performance_memory_policy as policy
import verify_html_performance_evidence as gate
import performance_memory_evidence_cases_memory_evidence_fixture


class PolicyScrollCases(performance_memory_evidence_cases_memory_evidence_fixture.MemoryEvidenceFixture):
    def test_paired_recomputes_v1_without_changing_raw_reports(self) -> None:
        before = {path: path.read_bytes() for path in self.paths}
        result = evidence.evaluate_paired(self.paths, self.expected, self.retained)
        self.assertEqual(result["v1Policy"], gate.evaluate_measurement_policy(self.paths, self.expected))
        self.assertEqual(result["policyPass"], True)
        self.assertEqual(result["formalAccepted"], False)
        self.assertEqual(set(gate._object(result["phases"], "phases")), set(gate.PHASES))
        self.assertEqual(before, {path: path.read_bytes() for path in self.paths})

    def test_incremental_policy_accepts_lower_candidate_memory(self) -> None:
        for path in self.paths:
            report = gate.read_json(path)
            for sample in gate._objects(report["samples"], "samples"):
                for phase in gate.PHASES:
                    entry = gate._object(gate._object(sample["phases"], "phases")[phase], "phase")
                    measured = gate._object(entry["measurement"], "measurement") if phase in (
                        "post_operation", "same_session_resize",
                    ) else entry
                    measured["peak_rss_bytes"] = (99 if path.name.startswith("candidate-") else 100) * policy.MIB
            path.write_text(json.dumps(report))
        result = evidence.evaluate_paired(
            self.paths, self.expected, self.retained,
            policy_version=policy.INCREMENTAL_RSS_POLICY_VERSION,
        )
        self.assertTrue(result["policyPass"])

    def test_explicit_v2_and_v3_keep_v1_and_apply_own_retention_budget(self) -> None:
        retained = [40 * policy.MIB] * 15 + [44 * policy.MIB] * 10
        legacy = evidence.evaluate_paired(self.paths, self.expected, retained,
                                          policy_version=policy.LEGACY_POLICY_VERSION)
        current = evidence.evaluate_paired(self.paths, self.expected, retained,
                                           policy_version=policy.PREVIOUS_POLICY_VERSION)
        latest = evidence.evaluate_paired(self.paths, self.expected, retained)
        self.assertEqual(legacy["version"], policy.LEGACY_POLICY_VERSION)
        self.assertEqual(current["version"], policy.PREVIOUS_POLICY_VERSION)
        self.assertEqual(latest["version"], policy.POLICY_VERSION)
        self.assertEqual(legacy["v1Policy"], current["v1Policy"])
        self.assertEqual(current["v1Policy"], latest["v1Policy"])
        self.assertFalse(legacy["policyPass"])
        self.assertTrue(current["policyPass"])
        self.assertTrue(latest["policyPass"])
        with self.assertRaisesRegex(ValueError, "unsupported memory policy version"):
            evidence.evaluate_paired(self.paths, self.expected, retained, policy_version="unknown")

    def test_paired_rejects_missing_or_unexecuted_reports(self) -> None:
        with self.assertRaises(ValueError):
            evidence.evaluate_paired(self.paths[:-1], self.expected, self.retained)
        candidate = next(path for path in self.paths if path.name == "candidate-0.json")
        report = gate.read_json(candidate)
        report["measurement_executed"] = False
        candidate.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, "actual measurements absent"):
            evidence.evaluate_paired(self.paths, self.expected, self.retained)

    def test_no_scroll_bookkeeping_is_not_render_time(self) -> None:
        self.set_full_y_comparison()
        saved = {path: path.read_bytes() for path in self.paths}
        legacy = evidence.evaluate_paired(self.paths, self.expected, self.retained)
        corrected = evidence.evaluate_paired(
            self.paths, self.expected, self.retained, policy_version=policy.ZERO_SCROLL_POLICY_VERSION,
        )
        self.assertFalse(legacy["policyPass"])
        self.assertTrue(corrected["policyPass"])
        self.assertEqual(legacy["aggregate"], corrected["aggregate"])
        self.assertEqual(legacy["v1Policy"], corrected["v1Policy"])
        self.assertEqual(saved, {path: path.read_bytes() for path in self.paths})

    def test_no_scroll_policy_still_rejects_actual_scroll_regression(self) -> None:
        self.set_full_y_comparison()
        self.set_actual_full_y_scroll()
        result = evidence.evaluate_paired(
            self.paths, self.expected, self.retained, policy_version=policy.ZERO_SCROLL_POLICY_VERSION,
        )
        self.assertFalse(result["policyPass"])

    def test_no_scroll_policy_still_rejects_retained_memory_growth(self) -> None:
        self.set_full_y_comparison()
        retained = [40 * policy.MIB] * 15 + [52 * policy.MIB] * 10
        result = evidence.evaluate_paired(
            self.paths, self.expected, retained, policy_version=policy.ZERO_SCROLL_POLICY_VERSION,
        )
        self.assertFalse(result["policyPass"])

    def test_cumulative_rss_policy_inherits_only_noop_full_y_peak_judgment(self) -> None:
        self.set_full_y_comparison()
        self.match_full_y_rss_to_re_display()
        result = evidence.evaluate_paired(
            self.paths, self.expected, self.retained,
            policy_version=policy.CUMULATIVE_RSS_POLICY_VERSION,
        )
        phases = gate._object(result["phases"], "phases")
        re_display = gate._object(phases["re_display"], "re-display result")
        full_y = gate._object(phases["full_y"], "full-Y result")
        self.assertTrue(result["policyPass"])
        self.assertEqual(full_y["category"], "inherited-re-display")
        self.assertEqual(full_y["inheritedCategory"], re_display["category"])
        self.assertEqual(full_y["peak_allowed"], re_display["peak_allowed"])
        self.assertEqual(gate._object(full_y["time_regression"], "full-Y timing")["test_performed"], False)

    def test_cumulative_rss_policy_rejects_nonidentical_full_y_rss(self) -> None:
        self.set_full_y_comparison()
        self.match_full_y_rss_to_re_display()
        path = next(path for path in self.paths if path.name == "candidate-0.json")
        report = gate.read_json(path)
        sample = gate._objects(report["samples"], "samples")[0]
        full_y = gate._object(gate._object(sample["phases"], "phases")["full_y"], "full-Y phase")
        full_y["peak_rss_bytes"] = (
            gate._integer(full_y["peak_rss_bytes"], "full-Y peak RSS") + 100 * policy.MIB
        )
        path.write_text(json.dumps(report))
        result = evidence.evaluate_paired(
            self.paths, self.expected, self.retained,
            policy_version=policy.CUMULATIVE_RSS_POLICY_VERSION,
        )
        self.assertFalse(result["policyPass"])
        phase = gate._object(gate._object(result["phases"], "phases")["full_y"], "full-Y result")
        self.assertNotEqual(phase["category"], "inherited-re-display")

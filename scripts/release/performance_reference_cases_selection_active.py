from __future__ import annotations
import json
from pathlib import Path
import html_performance_reference as reference
import performance_reference_cases_active_reference_fixture


class SelectionActiveCases(performance_reference_cases_active_reference_fixture.ActiveReferenceFixture):
    def test_selection_reads_the_requested_commit_and_rejects_missing_current_history(self) -> None:
        old = "a" * 40
        current = "b" * 40
        calls: list[tuple[str, ...]] = []
        def query(_root: Path, args: tuple[str, ...]) -> str:
            calls.append(args)
            if args[0] == "ls-tree":
                return reference.HISTORY_PATH if args[2] == current else ""
            return json.dumps(self.history())
        selected = reference.active_reference_at_commit(Path("/fixture"), current, query)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.record_id if selected else None, "first")
        self.assertIsNone(reference.active_reference_at_commit(Path("/fixture"), old, query,
                                                               allow_legacy_missing=True))
        with self.assertRaisesRegex(ValueError, "absent"):
            reference.active_reference_at_commit(Path("/fixture"), old, query)
        self.assertIn(("show", f"{current}:{reference.HISTORY_PATH}"), calls)

    def test_selection_uses_each_measured_commits_active_record(self) -> None:
        old, current = "a" * 40, "b" * 40
        first = self.history()
        later = self.history()
        rows = later["records"]
        assert isinstance(rows, list) and isinstance(rows[0], dict)
        second = dict(rows[0])
        second["id"] = "second"
        second["sourceCommit"] = "5" * 40
        rows.append(second)
        later["activeReferenceRecordId"] = "second"
        def query(_root: Path, args: tuple[str, ...]) -> str:
            if args[0] == "ls-tree":
                return reference.HISTORY_PATH
            return json.dumps(first if args[1].startswith(old + ":") else later)
        previous = reference.active_reference_at_commit(Path("/fixture"), old, query)
        selected = reference.active_reference_at_commit(Path("/fixture"), current, query)
        self.assertIsNotNone(previous)
        self.assertIsNotNone(selected)
        self.assertEqual(previous.record_id if previous else None, "first")
        self.assertEqual(selected.record_id if selected else None, "second")

    def test_selection_rejects_unaccepted_and_invalid_pins(self) -> None:
        cases = ("missing-active", "duplicate", "failed", "missing-pin", "slow")
        for case in cases:
            with self.subTest(case=case):
                history = self.history("missing" if case == "missing-active" else "first")
                records = history["records"]
                assert isinstance(records, list) and isinstance(records[0], dict)
                record = records[0]
                if case == "duplicate":
                    records.append(dict(record))
                elif case == "failed":
                    acceptance = record["measuredAcceptance"]
                    assert isinstance(acceptance, dict)
                    acceptance["performanceNonregression"] = False
                elif case == "missing-pin":
                    pins = record["referenceBuild"]
                    assert isinstance(pins, dict)
                    pins.pop("binarySha256")
                elif case == "slow":
                    phases = record["candidatePhaseStatistics"]
                    assert isinstance(phases, dict) and isinstance(phases["cold_open"], dict)
                    phases["cold_open"]["maxSampleSeconds"] = 3.0
                with self.assertRaises(ValueError):
                    reference.active_reference_at_commit(Path("/fixture"), "b" * 40,
                                                         self.history_query(history))

    def test_v2_active_reference_accepts_memory_policy_and_rejects_invalid_boundaries(self) -> None:
        history = self.history()
        history["schema"] = "krr-html-performance-history-v2"
        history["activeReferenceSelectionNote"] = "selected by the recorded policy"
        records = history["records"]
        assert isinstance(records, list) and isinstance(records[0], dict)
        records[0]["memoryPolicy"] = self.memory_policy()
        legacy_record = dict(records[0])
        legacy_record["id"] = "legacy"
        legacy_record.pop("memoryPolicy")
        records.append(legacy_record)
        selected = reference.active_reference_at_commit(
            Path("/fixture"), "b" * 40, self.history_query(history),
        )
        self.assertIsNotNone(selected)
        self.assertEqual(selected.record_id if selected else None, "first")

        v1_history = self.history()
        v1_records = v1_history["records"]
        assert isinstance(v1_records, list) and isinstance(v1_records[0], dict)
        v1_records[0]["memoryPolicy"] = self.memory_policy()
        with self.assertRaisesRegex(ValueError, "v1 history cannot contain"):
            reference.active_reference_at_commit(
                Path("/fixture"), "b" * 40, self.history_query(v1_history),
            )

        invalid_policy_values: tuple[tuple[str, object], ...] = (
            ("version", "unsupported-memory-policy"),
            ("policySha256", "A" * 64),
            ("retentionEvidenceSha256", "bad"),
            ("candidateConditions", 83),
            ("acceptedConditions", 83),
            ("warmupCycles", 4),
            ("measuredCycles", 24),
        )
        for field, value in invalid_policy_values:
            with self.subTest(field=field):
                malformed = json.loads(json.dumps(history))
                malformed_records = malformed["records"]
                assert isinstance(malformed_records, list) and isinstance(malformed_records[0], dict)
                policy = malformed_records[0]["memoryPolicy"]
                assert isinstance(policy, dict)
                policy[field] = value
                with self.assertRaises(ValueError):
                    reference.active_reference_at_commit(
                        Path("/fixture"), "b" * 40, self.history_query(malformed),
                    )

        malformed = json.loads(json.dumps(history))
        malformed_records = malformed["records"]
        assert isinstance(malformed_records, list) and isinstance(malformed_records[0], dict)
        acceptance = malformed_records[0]["measuredAcceptance"]
        assert isinstance(acceptance, dict)
        acceptance["performanceNonregression"] = False
        with self.assertRaises(ValueError):
            reference.active_reference_at_commit(
                Path("/fixture"), "b" * 40, self.history_query(malformed),
            )

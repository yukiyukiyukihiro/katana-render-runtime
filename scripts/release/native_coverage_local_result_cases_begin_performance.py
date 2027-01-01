from __future__ import annotations
import coverage_anchor_records
import coverage_local_policy
import coverage_local_sources
import hashlib
import json
import os
from pathlib import Path
from typing import cast
from unittest.mock import patch
import native_coverage_local_anchor as local_anchor
import native_coverage_local_result as local_result
import native_coverage_result as coverage_result
import native_coverage_result_cases_support as fixture_helpers
import native_coverage_local_result_cases_native_coverage_local_result_fixture


class BeginPerformanceCases(native_coverage_local_result_cases_native_coverage_local_result_fixture.NativeCoverageLocalResultFixture):
    def test_performance_begin_revokes_old_receipt_until_new_collection_succeeds(self) -> None:
        self.prepare_reports()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            initial_key = local_result.local_key(self.root, "performance")
            local_result.local_begin(self.root, "performance")
            local_result.local_finish(self.root, "performance", 0)
            self.assertTrue(
                local_result.local_collection_validate(self.root, "performance")["valid"]
            )
            self.assertEqual(
                local_result.local_key(self.root, "performance")["fingerprint"],
                initial_key["fingerprint"],
            )

            receipt_path = (
                self.root / coverage_result.REPORT_DIRECTORY / "performance-local-result.json"
            )
            old_receipt = receipt_path.read_bytes()
            anchor_directory = local_anchor._anchor_directory(self.root, create=False)
            self.assertIsNotNone(anchor_directory)
            previous_anchor = local_anchor._read(cast(Path, anchor_directory), "performance")
            if previous_anchor is None:
                self.fail("performance anchor is missing")

            local_result.local_begin(self.root, "performance")
            pending_anchor = local_anchor._read(cast(Path, anchor_directory), "performance")
            if pending_anchor is None:
                self.fail("performance anchor disappeared after begin")
            self.assertEqual(pending_anchor["state"], "pending")
            self.assertEqual(pending_anchor["epoch"], previous_anchor["epoch"])
            self.assertEqual(
                local_result.local_key(self.root, "performance")["fingerprint"],
                initial_key["fingerprint"],
            )
            with self.assertRaisesRegex(local_result.LocalCoverageError, "successfully"):
                local_result.local_finish(self.root, "performance", 1)
            with self.assertRaisesRegex(local_result.LocalCoverageError, "anchor"):
                local_result.local_collection_validate(self.root, "performance")
            self.assertEqual(receipt_path.read_bytes(), old_receipt)
            refreshed_key = local_result.local_key(self.root, "performance")
            self.assertNotEqual(refreshed_key["fingerprint"], initial_key["fingerprint"])

            local_result.local_begin(self.root, "performance")
            local_result.local_finish(self.root, "performance", 0)
            self.assertTrue(
                local_result.local_collection_validate(self.root, "performance")["valid"]
            )
            self.assertEqual(
                local_result.local_key(self.root, "performance")["fingerprint"],
                refreshed_key["fingerprint"],
            )

    def test_performance_begin_anchor_write_failure_stops_before_run_start(self) -> None:
        self.prepare_reports()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            local_result.local_key(self.root, "performance")
            local_result.local_begin(self.root, "performance")
            local_result.local_finish(self.root, "performance", 0)
            run_path = self.root / coverage_result.REPORT_DIRECTORY / "performance-local-run.json"
            previous_run = run_path.read_bytes()

            with patch.object(coverage_anchor_records, "_write", return_value=False):
                with self.assertRaisesRegex(local_result.LocalCoverageError, "marked pending"):
                    local_result.local_begin(self.root, "performance")
            self.assertEqual(run_path.read_bytes(), previous_run)

    def test_changed_source_context_or_report_bytes_reject(self) -> None:
        self.prepare_reports()
        current_source = [self.source_state]
        current_context = [self.context]
        with (
            patch.object(
                coverage_local_sources, "_source_state", side_effect=lambda _: current_source[0]
            ),
            patch.object(
                coverage_local_policy, "_local_context", side_effect=lambda _: current_context[0]
            ),
            patch.dict(os.environ, {"MOON_TASK_ID": "krr:unit-test"}, clear=True),
        ):
            local_result.local_key(self.root, "root")
            current_source[0] = {
                **self.source_state,
                "sourceDigest": "d" * 64,
                "coverageInputDigest": "e" * 64,
            }
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_begin(self.root, "root")
            current_source[0] = self.source_state
            self.begin_producer("root")
            current_source[0] = {
                **self.source_state,
                "sourceDigest": "d" * 64,
                "coverageInputDigest": "e" * 64,
            }
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_finish(self.root, "root", 0)
            current_source[0] = self.source_state
            self.begin_producer("root")
            current_context[0] = self.make_context(False)
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_finish(self.root, "root", 0)
            current_context[0] = self.context
            self.begin_producer("root")
            local_result.local_finish(self.root, "root", 0)
            report = self.root / coverage_result.REPORT_DIRECTORY / "root.json"
            fixture_helpers.write_fixture_report(
                self.root, "root", count=13, covered=13
            )
            receipt_path = (
                self.root / coverage_result.REPORT_DIRECTORY / "root-local-result.json"
            )
            receipt = cast(dict[str, object], json.loads(receipt_path.read_bytes()))
            domains = cast(list[dict[str, object]], receipt["domains"])
            self.assertNotEqual(
                hashlib.sha256(report.read_bytes()).hexdigest(), domains[0]["sha256"]
            )
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_collection_validate(self.root, "root")

    def test_standalone_just_begin_can_start_without_a_moon_key_probe(self) -> None:
        self.prepare_reports()
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
            patch.dict(os.environ, {}, clear=True),
        ):
            self.assertTrue(local_result.local_begin(self.root, "root")["started"])
            local_result.local_finish(self.root, "root", 0)
            self.assertTrue(local_result.local_validate(self.root, "root")["valid"])

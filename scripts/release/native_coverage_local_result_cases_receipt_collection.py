from __future__ import annotations
import coverage_local_policy
import coverage_local_sources
import json
import os
from typing import cast
from unittest.mock import patch
import native_coverage_local_result as local_result
import native_coverage_result as coverage_result
import native_coverage_result_cases_support as fixture_helpers
import native_coverage_local_result_cases_native_coverage_local_result_fixture


class ReceiptCollectionCases(native_coverage_local_result_cases_native_coverage_local_result_fixture.NativeCoverageLocalResultFixture):
    def test_collection_receipt_symlink_is_rejected(self) -> None:
        self.prepare_reports()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            local_result.local_collect_finish(self.root, "root", 0)
            receipt = self.root / coverage_result.REPORT_DIRECTORY / "root-local-result.json"
            target = self.root / "receipt-target.json"
            target.write_text(receipt.read_text(encoding="utf-8"), encoding="utf-8")
            receipt.unlink()
            receipt.symlink_to(target)
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_validate(self.root, "root")

    def test_missing_performance_report_never_creates_receipt(self) -> None:
        self.prepare_reports()
        candidate = self.root / coverage_result.REPORT_DIRECTORY / "candidate.json"
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("performance")
            candidate.unlink()
            with self.assertRaises(coverage_result.CoverageResultError):
                local_result.local_finish(self.root, "performance", 0)
        self.assertFalse(
            (
                self.root
                / coverage_result.REPORT_DIRECTORY
                / "performance-local-result.json"
            ).exists()
        )

    def test_tool_and_thread_profile_changes_reject_finish(self) -> None:
        self.prepare_reports()
        current_context = [self.context]
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(
                coverage_local_policy, "_local_context", side_effect=lambda _: current_context[0]
            ),
        ):
            self.begin_producer("root")
            changed = dict(self.context)
            changed["tools"] = {
                **cast(dict[str, str], self.context["tools"]),
                "rustc": "rustc-drift",
            }
            changed.pop("hostContextSha256")
            changed["hostContextSha256"] = local_result._digest(changed)
            current_context[0] = changed
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_finish(self.root, "root", 0)
            current_context[0] = self.context
            self.begin_producer("root")
            recorded_threads = local_result._threads()
            changed_threads = "1" if recorded_threads != "1" else "2"
            with patch.dict(os.environ, {"TEST_THREADS": changed_threads}):
                self.assertNotEqual(local_result._threads(), recorded_threads)
                with self.assertRaises(local_result.LocalCoverageError):
                    local_result.local_finish(self.root, "root", 0)
            self.begin_producer("root")
            with patch.dict(os.environ, {"CARGO": "cargo-local-override"}):
                with self.assertRaises(local_result.LocalCoverageError):
                    local_result.local_finish(self.root, "root", 0)

    def test_build_jobs_environment_change_rejects_collection_finish(self) -> None:
        self.prepare_reports()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            recorded_jobs = os.environ.get("CARGO_BUILD_JOBS", "")
            changed_jobs = "1" if recorded_jobs != "1" else "2"
            with patch.dict(os.environ, {"CARGO_BUILD_JOBS": changed_jobs}):
                with self.assertRaises(local_result.LocalCoverageError):
                    local_result.local_finish(self.root, "root", 0)

    def test_malformed_report_and_tampered_receipt_reject_validation(self) -> None:
        self.prepare_reports()
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            local_result.local_finish(self.root, "root", 0)
            report = self.root / coverage_result.REPORT_DIRECTORY / "root.json"
            report.write_text("{malformed\n")
            with self.assertRaises(coverage_result.CoverageResultError):
                local_result.local_validate(self.root, "root")
            fixture_helpers.write_fixture_report(self.root, "root")
            self.begin_producer("root")
            local_result.local_finish(self.root, "root", 0)
            receipt_path = (
                self.root / coverage_result.REPORT_DIRECTORY / "root-local-result.json"
            )
            receipt = cast(dict[str, object], json.loads(receipt_path.read_bytes()))
            receipt["producerExit"] = 1
            receipt_path.write_text(json.dumps(receipt) + "\n")
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_validate(self.root, "root")

    def test_uncacheable_context_requires_current_per_run_token(self) -> None:
        self.prepare_reports()
        self.context = self.make_context(False)
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            for producer in ("root", "performance"):
                with self.subTest(producer=producer):
                    first = local_result.local_key(self.root, producer)
                    local_result.local_begin(self.root, producer)
                    local_result.local_finish(self.root, producer, 0)
                    self.assertTrue(local_result.local_validate(self.root, producer)["valid"])
                    second = local_result.local_key(self.root, producer)
                    self.assertNotEqual(first["fingerprint"], second["fingerprint"])
                    with self.assertRaises(local_result.LocalCoverageError):
                        local_result.local_validate(self.root, producer)

from __future__ import annotations
import coverage_local_policy
import coverage_local_sources
import io
import json
from typing import cast
from unittest.mock import patch
import native_coverage_local_result as local_result
import native_coverage_result as coverage_result
import native_coverage_local_result_cases_native_coverage_local_result_fixture


class ReceiptBindsCases(native_coverage_local_result_cases_native_coverage_local_result_fixture.NativeCoverageLocalResultFixture):
    def test_resource_drift_reports_component_digests_and_rejects_collection(self) -> None:
        self.prepare_reports()
        changed_context = {**self.context, "resourcesSha256": "d" * 64}
        changed_context.pop("hostContextSha256")
        changed_context["hostContextSha256"] = local_result._digest(changed_context)
        stderr = io.StringIO()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", side_effect=[self.context, self.context, changed_context]),
            patch("sys.stderr", stderr),
        ):
            self.begin_producer("root")
            with self.assertRaisesRegex(local_result.LocalCoverageError, "anchor identity differs"):
                local_result.local_collect_finish(self.root, "root", 0)
        begin, current = [json.loads(line)["coverageContext"] for line in stderr.getvalue().splitlines()]
        self.assertEqual((begin.pop("phase"), current.pop("phase")), ("begin", "current"))
        self.assertEqual(
            {key for key in begin if begin[key] != current[key]},
            {"resourcesSha256", "hostContextSha256"},
        )
        self.assertEqual(set(begin), {
            "producer", "cacheable", "hostSha256", "toolsSha256", "environmentSha256",
            "resourcesSha256", "hostContextSha256",
        })

    def test_cached_receipt_survives_later_ledger_only_change(self) -> None:
        self.prepare_reports()
        current_source = [self.source_state]
        with (
            patch.object(
                coverage_local_sources, "_source_state", side_effect=lambda _: current_source[0]
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            local_result.local_finish(self.root, "root", 0)
            receipt_path = (
                self.root / coverage_result.REPORT_DIRECTORY / "root-local-result.json"
            )
            receipt_bytes = receipt_path.read_bytes()
            current_source[0] = {**self.source_state, "sourceDigest": "d" * 64}
            self.assertTrue(local_result.local_validate(self.root, "root")["valid"])
            self.assertTrue(
                local_result.local_collection_validate(self.root, "root")["valid"]
            )
            self.assertEqual(receipt_path.read_bytes(), receipt_bytes)

    def test_root_receipt_binds_one_domain_and_strict_report_bytes(self) -> None:
        self.prepare_reports()
        with (
            patch.object(
                coverage_local_sources, "_source_state", side_effect=lambda _: self.source_state
            ),
            patch.object(
                coverage_local_policy, "_local_context", side_effect=lambda _: self.context
            ),
        ):
            key = local_result.local_key(self.root, "root")
            self.assertTrue(key["cacheable"])
            self.assertEqual(
                local_result.local_begin(self.root, "root")["started"], True
            )
            local_result.local_finish(self.root, "root", 0)
            self.assertTrue(local_result.local_validate(self.root, "root")["valid"])
            receipt = json.loads(
                (
                    self.root
                    / coverage_result.REPORT_DIRECTORY
                    / "root-local-result.json"
                ).read_bytes()
            )
        self.assertEqual(
            [
                row["domain"]
                for row in cast(list[dict[str, object]], receipt["domains"])
            ],
            ["root"],
        )
        self.assertEqual(receipt["authenticity"], local_result.AUTHENTICITY)

    def test_performance_receipt_binds_baseline_and_candidate_only(self) -> None:
        self.prepare_reports()
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("performance")
            local_result.local_finish(self.root, "performance", 0)
            local_result.local_validate(self.root, "performance")
        receipt = json.loads(
            (
                self.root
                / coverage_result.REPORT_DIRECTORY
                / "performance-local-result.json"
            ).read_bytes()
        )
        domains = cast(list[dict[str, object]], receipt["domains"])
        self.assertEqual(
            [row["domain"] for row in domains],
            ["performance-baseline", "performance-candidate"],
        )

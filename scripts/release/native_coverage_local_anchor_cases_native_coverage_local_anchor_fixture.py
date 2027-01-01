from __future__ import annotations
import coverage_local_policy
import coverage_local_sources
import json
import os
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch
import native_coverage_local_result as local_result
import native_coverage_result as coverage_result
import native_coverage_result_cases_support as fixture_helpers


class NativeCoverageLocalAnchorFixture(unittest.TestCase):
    def _reset_fixture_repository(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        fixture_helpers.initialize_fixture_repository(self.root)

    def setUp(self) -> None:
        self._reset_fixture_repository()

    @staticmethod
    def _make_source_state() -> dict[str, str]:
        return {
            "schema": local_result.SOURCE_INPUTS_SCHEMA,
            "sourceDigest": "a" * 64,
            "coverageInputDigest": "b" * 64,
        }

    def _make_context(self) -> dict[str, object]:
        context: dict[str, object] = {
            "schema": local_result.LOCAL_CONTEXT_SCHEMA,
            "cacheable": True,
            "missReasons": [],
            "host": {
                "os": "macos",
                "productVersion": "15",
                "buildVersion": "24",
                "architecture": "arm64",
            },
            "tools": {key: f"{key}-1" for key in local_result.LOCAL_TOOL_KEYS},
            "environmentSha256": "d" * 64,
            "resourcesSha256": "e" * 64,
        }
        context["hostContextSha256"] = local_result._digest(context)
        return context

    def _rewrite_producer_outputs(self, producer: str) -> None:
        receipt_path = (
            self.root
            / coverage_result.REPORT_DIRECTORY
            / f"{producer}-local-result.json"
        )
        receipt = json.loads(receipt_path.read_bytes())
        domains = local_result._producer_domains(producer)
        report_names = {
            "root": "root.json",
            "performance-baseline": "baseline.json",
            "performance-candidate": "candidate.json",
        }
        for domain in domains:
            report_path = (
                self.root / coverage_result.REPORT_DIRECTORY / report_names[domain]
            )
            report = json.loads(report_path.read_bytes())
            report["version"] = "2.0.2"
            report_path.write_text(json.dumps(report), encoding="utf-8")
        receipt["domains"] = local_result._collection_report_records(self.root, producer)
        receipt_path.write_text(
            json.dumps(receipt, sort_keys=True) + "\n", encoding="utf-8"
        )

    def _assert_corruption_requires_fresh_run(
        self, producer: str, corrupt: Callable[[], None], error: str
    ) -> None:
        key = local_result.local_key(self.root, producer)
        local_result.local_begin(self.root, producer)
        local_result.local_finish(self.root, producer, 0)
        corrupt()
        with self.assertRaisesRegex(local_result.LocalCoverageError, error):
            local_result.local_validate(self.root, producer)
        fresh_key = local_result.local_key(self.root, producer)
        self.assertNotEqual(key["fingerprint"], fresh_key["fingerprint"])
        local_result.local_begin(self.root, producer)
        local_result.local_finish(self.root, producer, 0)
        self.assertTrue(local_result.local_validate(self.root, producer)["valid"])

    def _run_and_attack(self, producer: str) -> None:
        self._assert_corruption_requires_fresh_run(
            producer,
            lambda: self._rewrite_producer_outputs(producer),
            "anchor",
        )

    def _rewrite_reports_only(self, producer: str) -> None:
        for domain in local_result._producer_domains(producer):
            report = self.root / coverage_result.REPORT_DIRECTORY / (
                local_result.REPORT_NAMES[domain]
            )
            report.write_bytes(report.read_bytes() + b" ")

    def _with_valid_fixture_context(
        self, producer: str, exercise: Callable[[str], None]
    ) -> None:
        for domain in ("root", "baseline", "candidate"):
            fixture_helpers.write_fixture_report(self.root, domain)
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self._make_source_state()
            ),
            patch.object(
                coverage_local_policy, "_local_context", return_value=self._make_context()
            ),
            patch.dict(os.environ, {}, clear=True),
        ):
            exercise(producer)

from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
import native_coverage_local_result as local_result
import native_coverage_result_cases_support as fixture_helpers


class NativeCoverageLocalResultFixture(unittest.TestCase):
    @staticmethod
    def make_context(cacheable: bool) -> dict[str, object]:
        context: dict[str, object] = {
            "schema": local_result.LOCAL_CONTEXT_SCHEMA,
            "cacheable": cacheable,
            "missReasons": [] if cacheable else ["font_inventory_incomplete"],
            "host": {
                "os": "macos",
                "productVersion": "15",
                "buildVersion": "24",
                "architecture": "arm64",
            },
            "tools": {key: f"{key}-1" for key in local_result.LOCAL_TOOL_KEYS},
            "environmentSha256": "b" * 64,
            "resourcesSha256": "c" * 64,
        }
        context["hostContextSha256"] = local_result._digest(context)
        return context

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        fixture_helpers.initialize_fixture_repository(self.root)
        self.source_digest = "a" * 64
        self.coverage_input_digest = "f" * 64
        self.source_state = {
            "schema": local_result.SOURCE_INPUTS_SCHEMA,
            "sourceDigest": self.source_digest,
            "coverageInputDigest": self.coverage_input_digest,
        }
        self.context = self.make_context(True)

    def prepare_reports(self) -> None:
        for domain in ("root", "baseline", "candidate"):
            fixture_helpers.write_fixture_report(self.root, domain)

    def begin_producer(self, producer: str) -> None:
        local_result.local_key(self.root, producer)
        local_result.local_begin(self.root, producer)

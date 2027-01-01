from __future__ import annotations
import coverage_local_sources
import importlib
import types
from unittest.mock import patch
import native_coverage_local_result as local_result
import native_coverage_result_cli as result_cli
import native_coverage_local_result_cases_native_coverage_local_result_fixture


class ProducerUnknownCases(native_coverage_local_result_cases_native_coverage_local_result_fixture.NativeCoverageLocalResultFixture):
    def test_unknown_producer_and_malformed_context_reject(self) -> None:
        with self.assertRaises(local_result.LocalCoverageError):
            local_result.local_key(self.root, "all")
        bad_context = dict(self.context)
        bad_context["unexpected"] = "value"
        fake_module = types.SimpleNamespace(collect_local_context=lambda _: bad_context)
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(importlib, "import_module", return_value=fake_module),
        ):
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_key(self.root, "root")

    def test_cli_requires_explicit_fingerprint_mode_and_routes_local_producer(
        self,
    ) -> None:
        parser = result_cli._parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(
                ["--repo", str(self.root), "local-key", "--producer", "root"]
            )
        args = parser.parse_args(
            [
                "--repo",
                str(self.root),
                "local-key",
                "--producer",
                "root",
                "--moon-fingerprint",
            ]
        )
        expected = {
            "schema": local_result.KEY_SCHEMA,
            "producer": "root",
            "cacheable": True,
            "fingerprint": "e" * 64,
        }
        with patch.object(local_result, "local_key", return_value=expected):
            self.assertEqual(result_cli._run(args), expected)

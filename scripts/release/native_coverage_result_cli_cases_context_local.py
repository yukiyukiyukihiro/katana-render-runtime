from __future__ import annotations
import io
import json
from contextlib import redirect_stdout
from unittest.mock import patch
import native_coverage_result as coverage_result
import native_coverage_result_cli as result_cli
import native_coverage_local_context as local_context
import native_coverage_result_cli_cases_native_coverage_result_cli_fixture


class ContextLocalCases(native_coverage_result_cli_cases_native_coverage_result_cli_fixture.NativeCoverageResultCliFixture):
    def test_local_diagnose_parser_requires_fixed_producer(self) -> None:
        parsed = result_cli._parser().parse_args(
            ["--repo", str(self.root), "local-diagnose", "--producer", "performance"]
        )
        self.assertEqual(parsed.command, "local-diagnose")
        with self.assertRaises(SystemExit):
            result_cli._parser().parse_args(
                ["--repo", str(self.root), "local-diagnose", "--producer", "arbitrary"]
            )

    def test_failure_payloads_distinguish_policy_from_invalid_collection(self) -> None:
        policy_output = io.StringIO()
        with patch.object(result_cli, "_run", side_effect=coverage_result.CoveragePolicyError("below 100/0")), \
             redirect_stdout(policy_output):
            policy = result_cli.main(["--repo", str(self.root), "local-validate", "--producer", "root"])
        self.assertEqual(policy, 1)
        self.assertEqual(json.loads(policy_output.getvalue()), {"failure": "coverage-policy", "valid": False})
        invalid_output = io.StringIO()
        with patch.object(result_cli, "_run", side_effect=coverage_result.CoverageResultError("receipt changed")), \
             redirect_stdout(invalid_output):
            invalid = result_cli.main(["--repo", str(self.root), "local-validate", "--producer", "root"])
        self.assertEqual(invalid, 1)
        self.assertEqual(json.loads(invalid_output.getvalue()), {"failure": "invalid-collection", "valid": False})

    def test_collect_context_is_registered_without_accepting_context_input(self) -> None:
        result = self.invoke("collect-context", "--context", str(self.context_path))
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_font_context_dispatches_to_supported_host_inventory(self) -> None:
        expected = {
            "schema": "krr-font-environment-v1", "cacheable": True,
            "platform": "Darwin", "inventorySha256": "a" * 64,
            "recordCount": 3, "missReasons": [], "pythonVersion": "3.14.3",
        }
        output = io.StringIO()
        with patch.object(local_context, "collect_font_inventory", return_value=("a" * 64, 3)) as collect, \
             patch("native_coverage_result_cli.sys.platform", "darwin"), redirect_stdout(output):
            exit_code = result_cli.main(["--repo", str(self.root), "font-context"])
        self.assertEqual(exit_code, 0)
        actual = json.loads(output.getvalue())
        self.assertEqual(actual["schema"], expected["schema"])
        self.assertEqual(actual["inventorySha256"], expected["inventorySha256"])
        self.assertEqual(actual["recordCount"], expected["recordCount"])
        self.assertRegex(actual["pythonExecutableSha256"], r"^[0-9a-f]{64}$")
        collect.assert_called_once_with()

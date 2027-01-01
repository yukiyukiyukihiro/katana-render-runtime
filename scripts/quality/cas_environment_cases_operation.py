from __future__ import annotations
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from moon_probe_inputs import MOON_TASK_CONTEXT_VARIABLES
from runtime_script_moon_cas import (
    RUNTIME_CAS_DIAGNOSTIC_TARGET,
    _runtime_cas_operation_result,
    _runtime_cas_operation_role,
    _runtime_cas_has_dedicated_task_environment,
    _runtime_cas_report_is_fresh,
    _runtime_cas_child_environment,
)


class CasEnvironmentOperationTest(unittest.TestCase):
    def test_operation_observer_roles_are_scoped(self) -> None:
        cases = (
            ("validate-all", "metadata"),
            ("host-verify", "metadata"),
            ("identity:runtime-unused-check", "metadata"),
            ("identity-all", "metadata"),
            ("ensure-all", "build"),
        )
        for operation, expected in cases:
            with self.subTest(operation=operation):
                self.assertEqual(_runtime_cas_operation_role(operation), expected)
        with self.assertRaises(RuntimeError):
            _runtime_cas_operation_role("unknown")

    def test_moon_target_requires_canonical_target_and_bare_task_id(self) -> None:
        valid = {
            "MOON_TARGET": RUNTIME_CAS_DIAGNOSTIC_TARGET,
            "MOON_TASK_ID": "runtime-script-cas-diagnostic",
        }
        self.assertTrue(_runtime_cas_has_dedicated_task_environment(valid))
        for value in (
            {**valid, "MOON_TASK_ID": "wrong-task"},
            {**valid, "MOON_TARGET": "other:runtime-script-cas-diagnostic"},
            {**valid, "MOON_TASK_ID": "krr:runtime-script-cas-diagnostic"},
            {"MOON_TARGET": valid["MOON_TARGET"]},
        ):
            with self.subTest(value=value):
                self.assertFalse(_runtime_cas_has_dedicated_task_environment(value))

    def test_report_freshness_rejects_stale_or_missing_run_report(self) -> None:
        previous = "a" * 64
        self.assertTrue(_runtime_cas_report_is_fresh(previous, {"runReportSha256": "b" * 64}))
        self.assertFalse(_runtime_cas_report_is_fresh(previous, {"runReportSha256": previous}))
        self.assertFalse(_runtime_cas_report_is_fresh(previous, {}))

    def test_context_target_and_child_environment_policy(self) -> None:
        cases: tuple[tuple[str, dict[str, str], bool], ...] = (
            (
                "outside-moon",
                {"PATH": "/fixture/bin", "MOON_CACHE": "disabled"},
                False,
            ),
            (
                "diagnostic-target",
                {
                    **{name: "fixture-context" for name in MOON_TASK_CONTEXT_VARIABLES},
                    "MOON_TASK_ID": "fixture-task",
                    "MOON_TARGET": RUNTIME_CAS_DIAGNOSTIC_TARGET,
                    "PATH": "/fixture/bin",
                    "MOON_CACHE": "disabled",
                },
                True,
            ),
            (
                "other-target",
                {"MOON_TASK_ID": "fixture-task", "MOON_TARGET": "krr:other"},
                True,
            ),
            ("missing-target", {"MOON_TASK_ID": "fixture-task"}, True),
        )
        for name, source, rejected in cases:
            with self.subTest(name=name):
                if rejected:
                    with self.assertRaises(RuntimeError):
                        _runtime_cas_child_environment(source)
                    continue

                child = _runtime_cas_child_environment(source)
                self.assertEqual(child.get("PATH"), source.get("PATH"))
                self.assertEqual(child["MOON_CACHE"], "read-write")
                self.assertEqual(child["MOON_CACHE_CAS_VERIFY_INTEGRITY"], "true")
                self.assertEqual(child["MOON_EXPERIMENT_CAS_OUTPUTS_CACHE"], "true")
                for variable in MOON_TASK_CONTEXT_VARIABLES:
                    self.assertNotIn(variable, child)

    def test_operation_result_rejects_unknown_and_ambiguous_payloads(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "stdout.raw"
            cases = (
                ("unknown", "unknown", "{}\n"),
                ("producer", "identity:not-a-producer", "{}\n"),
                ("missing", "validate-all", "unittest output\n"),
                (
                    "unknown-prefix",
                    "validate-all",
                    'other-task | {"schema":"krr-runtime-script-validation-all-v1","valid":true}\n',
                ),
                (
                    "multiple",
                    "validate-all",
                    '{"schema":"krr-runtime-script-validation-all-v1","valid":true}\n'
                    '{"schema":"krr-runtime-script-validation-all-v1","valid":true}\n',
                ),
            )
            for name, operation, contents in cases:
                with self.subTest(name=name):
                    path.write_text(contents)
                    with self.assertRaises(RuntimeError):
                        _runtime_cas_operation_result(path, operation)

            path.write_text(
                f"{RUNTIME_CAS_DIAGNOSTIC_TARGET} | "
                '{"schema":"krr-runtime-script-validation-all-v1","valid":true}\n'
            )
            self.assertEqual(
                _runtime_cas_operation_result(path, "validate-all")["valid"],
                True,
            )

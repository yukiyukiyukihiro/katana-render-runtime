from __future__ import annotations
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch
from moon_probe_inputs import RUNTIME_UNUSED_LEAF_IDS
from runtime_script_moon_cas import (
    RUNTIME_CAS_DIAGNOSTIC_TARGET,
    RuntimeScriptCasDiagnostic,
    _runtime_cas_controlled_failed_closed,
    _runtime_cas_operation_result,
    _runtime_cas_has_verified_seed,
    run_runtime_cas_operation,
)
from cas_environment_cases_support import epoch_fixture


class CasEnvironmentIdentityTest(unittest.TestCase):
    def test_identity_all_requires_each_fixed_producer_once(self) -> None:
        rows = [{"schema": "krr-runtime-script-identity-v2", "producer": producer}
                for producer in RUNTIME_UNUSED_LEAF_IDS]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "stdout.raw"
            def write(identities: object, schema: str = "krr-runtime-script-identities-v1") -> None:
                path.write_text(json.dumps({"schema": schema, "identities": identities}) + "\n")
            write(rows)
            self.assertEqual(_runtime_cas_operation_result(path, "identity-all")["identities"], rows)
            cases = (
                (rows[:-1], "krr-runtime-script-identities-v1"),
                (rows + [rows[0]], "krr-runtime-script-identities-v1"),
                (rows[:-1] + [{"schema": "krr-runtime-script-identity-v2", "producer": "unknown"}],
                 "krr-runtime-script-identities-v1"),
                ([{**rows[0], "schema": "wrong"}, *rows[1:]], "krr-runtime-script-identities-v1"),
                (rows, "wrong"),
            )
            for identities, schema in cases:
                with self.subTest(schema=schema, identities=identities):
                    write(identities, schema)
                    with self.assertRaises(RuntimeError):
                        _runtime_cas_operation_result(path, "identity-all")
            write(rows)
            path.write_text(path.read_text() * 2)
            with self.assertRaises(RuntimeError):
                _runtime_cas_operation_result(path, "identity-all")

    def test_identity_set_uses_one_batch_and_preserves_all_pins(self) -> None:
        diagnostic = RuntimeScriptCasDiagnostic.__new__(RuntimeScriptCasDiagnostic)
        fields = ("sourceManifestSha256", "sourceInputsSha256", "recipeSha256",
                  "toolEnvironmentSha256", "inputSha256", "identitySha256")
        rows = [{"schema": "krr-runtime-script-identity-v2", "producer": producer,
                 **{field: f"{producer}:{field}" for field in fields}}
                for producer in RUNTIME_UNUSED_LEAF_IDS]
        payload = {"schema": "krr-runtime-script-identities-v1", "identities": rows}
        with patch.object(diagnostic, "_moon_operation", return_value=(0, payload)) as operation:
            identities = diagnostic._identity_set("identity-before")
        operation.assert_called_once_with("identity-before", "identity-all")
        self.assertEqual(list(identities), list(RUNTIME_UNUSED_LEAF_IDS))
        self.assertEqual(diagnostic._identity_pins(identities),
                         {producer: {field: f"{producer}:{field}" for field in fields}
                          for producer in RUNTIME_UNUSED_LEAF_IDS})
        with (
            patch.object(diagnostic, "_moon_operation", return_value=(1, {})),
            self.assertRaisesRegex(RuntimeError, "identity collection failed"),
        ):
            diagnostic._identity_set("identity-before")

    def test_identity_all_operation_requires_the_dedicated_moon_task(self) -> None:
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(RuntimeError):
            run_runtime_cas_operation("identity-all")
        environment = {"MOON_TARGET": RUNTIME_CAS_DIAGNOSTIC_TARGET,
                       "MOON_TASK_ID": "runtime-script-cas-diagnostic"}
        with (
            patch.dict(os.environ, environment, clear=True),
            patch("runtime_cas_records.subprocess.run", return_value=MagicMock(returncode=0)) as run,
        ):
            self.assertEqual(run_runtime_cas_operation("identity-all"), 0)
        command = run.call_args.args[0]
        self.assertEqual(command[-1], "--all")
        self.assertNotIn("--producer", command)

    def test_repaired_result_rejects_each_changed_identity_pin(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        diagnostic.seed_report = None
        diagnostic.saved_files = {}
        fields = ("sourceManifestSha256", "sourceInputsSha256", "recipeSha256",
                  "toolEnvironmentSha256", "inputSha256", "identitySha256")
        before: dict[str, dict[str, object]] = {
            producer: {field: "original" for field in fields}
            for producer in RUNTIME_UNUSED_LEAF_IDS
        }
        baseline: dict[str, object] = {"identitySha256": "identity", "epoch": "old"}
        for field in fields:
            with self.subTest(field=field):
                after = {producer: dict(identity) for producer, identity in before.items()}
                after[RUNTIME_UNUSED_LEAF_IDS[0]][field] = "changed"
                with (
                    patch.object(diagnostic, "_validate_all"),
                    patch.object(diagnostic, "_identity_set", return_value=after),
                    patch("runtime_cas_paths.RUNTIME_CAS_OTHER_RECEIPTS", ()),
                    patch("runtime_cas_paths.RUNTIME_CAS_OTHER_JUNIT", ()),
                    patch("runtime_cas_files._runtime_cas_safe_file",
                          side_effect=lambda path: snapshot[path][0]),
                    self.assertRaisesRegex(RuntimeError, "source identity changed"),
                ):
                    diagnostic._assert_repaired(baseline, before)

    def test_verified_seed_requires_passed_fixed_task_and_archive(self) -> None:
        command = "just runtime-unused-script-verify-run runtime-unused-fragment-loader"
        task_meta: dict[str, object] = {"type": "task-execution", "command": command, "exitCode": 0}
        task = {"status": "passed", "meta": task_meta}
        archive = {"status": "passed", "meta": {"type": "archive-creation"}}
        action = {"status": "passed", "operations": [task, archive]}
        self.assertTrue(_runtime_cas_has_verified_seed(action))
        for invalid in (
            {**action, "status": "failed"},
            {**action, "operations": [task]},
            {**action, "operations": [task, {**archive, "status": "failed"}]},
            {**action, "operations": [task, task, archive]},
            {**action, "operations": [{**task, "meta": {**task_meta, "exitCode": 1}}, archive]},
            {**action, "operations": [{**task, "meta": {**task_meta, "command": "other"}}, archive]},
        ):
            with self.subTest(invalid=invalid):
                self.assertFalse(_runtime_cas_has_verified_seed(invalid))

    def test_controlled_failed_closed_requires_every_observed_boundary(self) -> None:
        cases = (
            ("controlled", 1, True, True, True, True),
            ("zero", 0, True, True, True, False),
            ("owned-output-present", 1, False, True, True, False),
            ("different-action", 1, True, False, True, False),
            ("producer-log-added", 1, True, True, False, False),
        )
        for name, exit_code, outputs_absent, same_action, logs_unchanged, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(
                    _runtime_cas_controlled_failed_closed(
                        exit_code, outputs_absent, same_action, logs_unchanged
                    ),
                    expected,
                )

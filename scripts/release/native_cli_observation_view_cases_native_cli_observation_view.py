from __future__ import annotations
import io
import json
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import native_cli_observation_view as view
from produce_html_performance_evidence import NativeCliCommandEvidence
from native_cli_observation_view_cases_support import cast_guard_cargo, run_view_symlink, run_view_text, valid_guard_observation, valid_observation
import native_cli_observation_view_cases_native_cli_observation_view_fixture


class NativeCliObservationViewCases(native_cli_observation_view_cases_native_cli_observation_view_fixture.NativeCliObservationViewFixture):
    def test_guard_v2_projects_only_fixed_fields(self) -> None:
        secret = "SYNTHETIC_GUARD_SECRET"
        payload = valid_guard_observation(secret)
        result, stdout, stderr = run_view_text(json.dumps(payload))
        self.assertEqual((result, stderr), (0, ""))
        self.assertNotIn(secret, stdout)
        summary = json.loads(stdout)
        self.assertEqual(set(summary), {"schema", "status", "pid", "actualExit", "signal", "reaped",
                                        "startedNs", "endedNs", "rawFdsClosed", "stdout", "stderr",
                                        "errorClasses", "errorCount", "errorReasons"})
        self.assertEqual(summary["errorClasses"], ["RuntimeError", "other"])
        self.assertEqual(summary["errorCount"], 2)
        self.assertEqual(summary["errorReasons"], ["other", "other"])
        self.assertEqual(summary["stdout"]["sha256"], "a" * 64)

    def test_guard_v2_classifies_only_exact_known_reasons(self) -> None:
        secret = "SYNTHETIC_DYNAMIC_REASON_SECRET"
        payload = valid_guard_observation(secret)
        payload["errors"] = ["RuntimeError: capacity metric unavailable or over capacity",
                             f"RuntimeError: capacity metric unavailable or over capacity {secret}"]
        result, stdout, stderr = run_view_text(json.dumps(payload))
        self.assertEqual((result, stderr), (0, ""))
        self.assertNotIn(secret, stdout)
        self.assertEqual(json.loads(stdout)["errorReasons"], ["capacity_unavailable_or_over_limit", "other"])

    def test_guard_v2_rejects_schema_field_and_type_drift(self) -> None:
        secret = "SYNTHETIC_GUARD_BAD_SECRET"
        mutations = (
            lambda row: row.update(schema="unknown-v2"),
            lambda row: row.update(extra=secret),
            lambda row: row.pop("scope"),
            lambda row: row.update(diagnosticOnly=False),
            lambda row: row.update(accepted=True),
            lambda row: row.update(externalGroupClosureRequired=False),
            lambda row: row.update(status="unknown"),
            lambda row: cast_guard_cargo(row).update(extra=secret),
            lambda row: cast_guard_cargo(row).pop("pid"),
            lambda row: cast_guard_cargo(row).update(pid=True),
            lambda row: cast_guard_cargo(row).update(endedNs=secret),
            lambda row: cast_guard_cargo(row).update(stdout={"path": secret}),
            lambda row: row.update(errors=[{"error": secret}]),
        )
        for mutation in mutations:
            payload = valid_guard_observation(secret)
            mutation(payload)
            self.assert_cli_rejects_payload(payload, secret)

    def test_summary_accepts_native_namedtuple_wrapper(self) -> None:
        secret = "SYNTHETIC_WRAPPER_SECRET_SENTINEL"
        payload = valid_observation()
        payload["environment"] = {"AUTH_KEY": secret}
        evidence = NativeCliCommandEvidence(payload, {"environment": secret})

        summary = json.dumps(view.safe_summary(evidence))

        self.assertNotIn(secret, summary)
        self.assertEqual(json.loads(summary)["actualExit"], 0)

    def test_summary_omits_private_command_and_environment_values(self) -> None:
        secret = "SYNTHETIC_SECRET_SENTINEL_DO_NOT_PRINT"
        payload = valid_observation()
        payload["argv"] = ["tool", "--token", secret]
        payload["environment"] = {"PLATFORM_AUTH_KEY": secret}
        payload["cwd"] = secret
        payload["label"] = secret
        lifecycle = {"environment": {"nested": secret}, "unexpected": secret}
        inputs = ({"observation": payload, "lifecycle": lifecycle}, [payload, lifecycle])
        for evidence in inputs:
            self.assert_safe_cli_summary(evidence, secret)

    def test_invalid_nested_fields_fail_without_echoing_secret(self) -> None:
        secret = "SYNTHETIC_NESTED_SECRET_SENTINEL"
        payload = valid_observation()
        payload["stdout"] = {
            "path": "/tmp/native-cli/stdout.log",
            "sha256": "a" * 64,
            "size": 12,
            "unexpected": {"secret": secret},
        }
        self.assert_cli_rejects_payload(payload, secret)

    def test_request_and_build_receipt_payloads_are_not_echoed(self) -> None:
        secret = "SYNTHETIC_PRIVATE_PAYLOAD_SENTINEL"
        payloads: tuple[tuple[str, dict[str, object]], ...] = (
            (
                "request",
                {
                    "schema": "krr-native-cli-guard-request-v2",
                    "environment": {"SYNTHETIC_AUTH": secret},
                },
            ),
            (
                "build receipt",
                {
                    "schema": "krr-native-cli-managed-build-v3",
                    "snapshotBefore": {
                        "environment": {"SYNTHETIC_AUTH": secret},
                    },
                },
            ),
        )
        for payload_type, payload in payloads:
            with self.subTest(payload_type=payload_type):
                self.assert_cli_rejects_payload(payload, secret)

    def test_duplicate_json_keys_fail_without_echoing_input(self) -> None:
        payload = json.dumps(valid_observation()).replace('"pid": 42', '"pid": 42, "pid": 43')
        result, stdout, stderr = run_view_text(payload)

        self.assertEqual(result, 2)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "invalid native CLI observation\n")

    def test_malformed_json_is_reported_without_echoing_input(self) -> None:
        secret = "SYNTHETIC_MALFORMED_SECRET"
        result, stdout, stderr = run_view_text("{" + secret)

        self.assertEqual(result, 2)
        self.assertEqual(stdout, "")
        self.assertNotIn(secret, stderr)
        self.assertEqual(stderr, "invalid native CLI observation\n")

    def test_symlink_input_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result, stdout, stderr = run_view_symlink(Path(temporary))

        self.assertEqual((result, stdout), (2, ""))
        self.assertEqual(stderr, "invalid native CLI observation\n")

    def test_argument_count_failure_is_generic(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = view.main(["private-argument", "secret"])

        self.assertEqual(result, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "invalid native CLI observation\n")

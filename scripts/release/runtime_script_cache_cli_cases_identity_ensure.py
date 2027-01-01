from __future__ import annotations
import script_cache_validation
from unittest.mock import patch
import native_coverage_local_anchor as local_anchor
import runtime_script_cache_cli as cache_cli
import runtime_script_identity as identity_collector
import runtime_script_producer as producer_runner
import runtime_script_profiles as profiles
import runtime_script_result as result
import runtime_script_result_verify as result_verify
from runtime_script_cache_cli_cases_support import PRODUCER, identity_report
import runtime_script_cache_cli_cases_run_ensure_fixture


class IdentityEnsureCases(runtime_script_cache_cli_cases_run_ensure_fixture.RunEnsureFixture):
    def test_legacy_identity_report_schema_is_rejected(self) -> None:
        legacy = identity_report(schema="krr-runtime-script-identity-v1")
        for entry in (
            "bound_identity",
            "validate_current",
            "run_current_before",
            "run_current_after",
        ):
            with self.subTest(entry=entry):
                self.setUp()
                if entry == "bound_identity":
                    with (
                        patch.object(
                            identity_collector,
                            "collect_identity_report",
                            return_value=legacy,
                        ),
                        self.assertRaisesRegex(
                            result.RuntimeScriptResultError, "identity is unavailable"
                        ),
                    ):
                        cache_cli.bound_identity(self.root)
                elif entry == "validate_current":
                    with (
                        patch.object(
                            identity_collector,
                            "collect_identity_report",
                            return_value=legacy,
                        ),
                        self.assertRaisesRegex(
                            result.RuntimeScriptResultError, "identity is unavailable"
                        ),
                    ):
                        cache_cli.validate_current(self.root)
                elif entry == "run_current_before":
                    with (
                        patch.object(
                            identity_collector,
                            "collect_execution_snapshot",
                            return_value=legacy,
                        ),
                        patch.object(producer_runner, "run_runtime_script") as run,
                        self.assertRaisesRegex(
                            result.RuntimeScriptResultError,
                            "current producer inputs are unavailable",
                        ),
                    ):
                        cache_cli.run_current(self.root)
                    run.assert_not_called()
                else:
                    run_identity = result.build_identity(PRODUCER, "e" * 64)
                    self.assert_run_current_rejects_identity_change(
                        identity_report(run_identity), legacy, run_identity
                    )

    def test_ensure_all_rechecks_batch_when_every_leaf_is_valid(self) -> None:
        reports = {
            producer: identity_report(f"{index + 1:064x}", producer=producer)
            for index, producer in enumerate(profiles.RUNTIME_SCRIPT_PROFILES)
        }
        with (
            patch.object(
                identity_collector,
                "collect_fixed_leaf_identity_reports",
                return_value=reports,
            ) as collect,
            patch.object(result_verify, "verify_receipt", return_value={"producer": PRODUCER}),
        ):
            result_report = cache_cli.ensure_all(self.root)
        self.assertFalse(result_report["recovered"])
        self.assertEqual(collect.call_count, 2)

    def test_ensure_all_recovers_only_invalid_leaf_then_revalidates_batch(self) -> None:
        reports = {
            producer: identity_report(f"{index + 1:064x}", producer=producer)
            for index, producer in enumerate(profiles.RUNTIME_SCRIPT_PROFILES)
        }
        invalid = min(profiles.RUNTIME_SCRIPT_PROFILES)
        validation = {
            "schema": "krr-runtime-script-validation-v1",
            "producer": invalid,
            "valid": True,
        }
        with (
            patch.object(
                identity_collector,
                "collect_fixed_leaf_identity_reports",
                return_value=reports,
            ) as collect,
            patch.object(
                script_cache_validation,
                "_validate_report",
                side_effect=[result.RuntimeScriptResultError("stale")]
                + [validation] * (len(reports) - 1)
                + [validation] * (2 * len(reports)),
            ),
            patch.object(cache_cli, "run_current", return_value={"producer": invalid}) as run,
        ):
            result_report = cache_cli.ensure_all(self.root)
        self.assertTrue(result_report["recovered"])
        self.assertEqual(run.call_args.args, (self.root, invalid))
        self.assertEqual(collect.call_count, 3)

    def test_unavailable_collector_fails_closed_without_creating_anchor(self) -> None:
        with patch.object(
            identity_collector,
            "collect_identity_report",
            return_value=identity_report(cacheable=False),
        ), self.assertRaisesRegex(result.RuntimeScriptResultError, "collector_unavailable"):
            cache_cli.current_key(self.root)

        anchor_dir = self.git_directory() / local_anchor.DIRECTORY_NAME
        self.assertFalse(anchor_dir.exists())

    def test_run_current_invalidates_anchor_when_identity_fields_change(self) -> None:
        changed_fields = (
            "sourceManifestSha256",
            "sourceInputsSha256",
            "recipeSha256",
            "toolEnvironmentSha256",
            "inputSha256",
            "identitySha256",
        )
        run_identity = result.build_identity(PRODUCER, "e" * 64)

        for field in changed_fields:
            with self.subTest(field=field):
                self.setUp()
                after = identity_report(run_identity)
                after[field] = "9" * 64
                self.assert_run_current_rejects_identity_change(
                    identity_report(run_identity), after, run_identity
                )

from __future__ import annotations
from unittest.mock import patch
import native_coverage_local_anchor as local_anchor
import runtime_script_cache_cli as cache_cli
import runtime_script_identity as identity_collector
import runtime_script_profiles as profiles
import runtime_script_result as result
import runtime_script_result_verify as result_verify
from runtime_script_cache_cli_cases_support import IDENTITY, PRODUCER, identity_report
import runtime_script_cache_cli_cases_run_ensure_fixture


class KeyValidationCases(runtime_script_cache_cli_cases_run_ensure_fixture.RunEnsureFixture):
    def test_same_source_current_key_is_stable_and_binds_source_pins(self) -> None:
        with patch.object(
            identity_collector,
            "collect_identity_report",
            return_value=identity_report(),
        ) as collect:
            first = cache_cli.current_key(self.root)
            second = cache_cli.current_key(self.root)

        self.assertEqual(first, second)
        self.assertEqual(first["schema"], "krr-runtime-script-key-v1")
        self.assertEqual(first["producer"], PRODUCER)
        self.assertEqual(collect.call_count, 2)
        report = collect.call_args.args
        self.assertEqual(report[0], self.root)
        self.assertEqual(report[1], PRODUCER)
        anchor_dir = self.git_directory() / local_anchor.DIRECTORY_NAME
        anchor_path = anchor_dir / local_anchor.PRODUCERS[PRODUCER]
        self.assertTrue(anchor_path.is_file())
        self.assertEqual(anchor_path.stat().st_mode & 0o777, 0o600)

    def test_validation_failure_changes_key_and_rejects_old_success(self) -> None:
        with patch.object(
            identity_collector,
            "collect_identity_report",
            return_value=identity_report(),
        ):
            first_key = cache_cli.current_key(self.root)
            anchor_dir = self.git_directory() / local_anchor.DIRECTORY_NAME
            anchor_path = anchor_dir / local_anchor.PRODUCERS[PRODUCER]
            old_anchor = local_anchor._read(anchor_dir, PRODUCER)
            self.assertIsNotNone(old_anchor)
            old_epoch = str(old_anchor["epoch"] if old_anchor else "")
            old_success = b"old-success-receipt"
            self.assertTrue(local_anchor.commit(self.root, PRODUCER, IDENTITY, old_epoch, old_success))
            self.assertTrue(local_anchor.verify(self.root, PRODUCER, IDENTITY, old_epoch, old_success))

            with patch.object(
                result_verify,
                "verify_receipt",
                side_effect=result.RuntimeScriptResultError("stale receipt"),
            ), self.assertRaises(result.RuntimeScriptResultError):
                cache_cli.validate_current(self.root)

            second_key = cache_cli.current_key(self.root)

        self.assertNotEqual(first_key["fingerprint"], second_key["fingerprint"])
        self.assertFalse(local_anchor.verify(self.root, PRODUCER, IDENTITY, old_epoch, old_success))
        self.assertTrue(anchor_path.is_file())

    def test_validation_success_keeps_key_and_anchor_epoch(self) -> None:
        with patch.object(
            identity_collector,
            "collect_identity_report",
            return_value=identity_report(),
        ):
            first_key = cache_cli.current_key(self.root)
            anchor_dir = self.git_directory() / local_anchor.DIRECTORY_NAME
            before = local_anchor._read(anchor_dir, PRODUCER)
            self.assertIsNotNone(before)
            with patch.object(result_verify, "verify_receipt", return_value={"producer": PRODUCER}):
                self.assertTrue(cache_cli.validate_current(self.root)["valid"])
            after = local_anchor._read(anchor_dir, PRODUCER)
            second_key = cache_cli.current_key(self.root)

        self.assertEqual(first_key, second_key)
        self.assertEqual(before, after)

    def test_validate_all_checks_each_fixed_profile(self) -> None:
        reports = {
            producer: identity_report(
                f"{index + 1:064x}", producer=producer
            )
            for index, producer in enumerate(profiles.RUNTIME_SCRIPT_PROFILES)
        }
        with (
            patch.object(
                identity_collector,
                "collect_fixed_leaf_identity_reports",
                return_value=reports,
            ) as collect,
            patch.object(result_verify, "verify_receipt", return_value={"producer": PRODUCER}) as verify,
        ):
            result_report = cache_cli.validate_all(self.root)

        self.assertTrue(result_report["valid"])
        validated = result_report["producers"]
        assert isinstance(validated, list)
        self.assertEqual(len(validated), len(profiles.RUNTIME_SCRIPT_PROFILES))
        self.assertEqual(collect.call_count, 1)
        self.assertEqual(verify.call_count, len(profiles.RUNTIME_SCRIPT_PROFILES))

    def test_validate_all_rejects_missing_or_mismatched_reports(self) -> None:
        first = next(iter(profiles.RUNTIME_SCRIPT_PROFILES))
        cases = [
            {},
            {first: identity_report(producer="wrong")},
            {first: identity_report(producer=first, cacheable=False)},
        ]
        for reports in cases:
            with self.subTest(reports=reports), patch.object(
                identity_collector,
                "collect_fixed_leaf_identity_reports",
                return_value=reports,
            ), self.assertRaises(result.RuntimeScriptResultError):
                cache_cli.validate_all(self.root)

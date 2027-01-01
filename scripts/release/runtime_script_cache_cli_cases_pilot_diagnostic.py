from __future__ import annotations
import native_coverage_local_anchor as local_anchor
import hashlib
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import cast
from unittest.mock import patch
import runtime_script_cache_cli as cache_cli
import runtime_script_identity as identity_collector
import runtime_script_profiles as profiles
import runtime_script_result as result
import runtime_script_result_verify as result_verify
import runtime_script_tool_fingerprint_inputs as pilot
from runtime_script_cache_cli_cases_support import IDENTITY, identity_report
import runtime_script_cache_cli_cases_run_ensure_fixture


class PilotDiagnosticCases(runtime_script_cache_cli_cases_run_ensure_fixture.RunEnsureFixture):
    def test_ensure_all_releases_leases_before_recovering_tampered_receipt(self) -> None:
        reports = self.prepare_all_profile_receipts()
        producer = sorted(profiles.RUNTIME_SCRIPT_PROFILES)[-1]
        receipt = self.root / result.RECEIPT_DIRECTORY / f"{producer}.json"
        receipt.write_bytes(receipt.read_bytes() + b" ")

        def recover(repo: Path, profile: str) -> dict[str, object]:
            self.assertEqual(repo, self.root)
            self.assertEqual(profile, producer)
            self.assert_no_profile_leases()
            self.prepare_profile_receipt(profile)
            return {"producer": profile, "valid": True, "executedGroups": 1}

        with (
            patch.object(identity_collector, "collect_fixed_leaf_identity_reports", return_value=reports),
            patch.object(cache_cli, "run_current", side_effect=recover),
        ):
            report = cache_cli.ensure_all(self.root)
        self.assertTrue(report["recovered"])
        self.assert_no_profile_leases()

    def test_all_fixed_profiles_reuse_only_verified_stable_receipts(self) -> None:
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            with self.subTest(producer=producer):
                self.prepare_profile_receipt(producer)
                snapshot = identity_report(producer=producer)
                with (
                    patch.object(identity_collector, "collect_identity_report", return_value=snapshot) as collect,
                    patch.object(result_verify, "verify_receipt", wraps=result_verify.verify_receipt) as verify,
                    patch.object(cache_cli, "run_current") as run,
                ):
                    report = cache_cli.ensure_current(self.root, producer)
                self.assertEqual(collect.call_count, 2)
                self.assertEqual(verify.call_count, 2)
                self.assertEqual(report["executedGroups"], 0)
                self.assertFalse(report["recovered"])
                self.assertEqual("diagnostic" in report, producer == pilot.PROFILE)
                self.assertFalse((self.root / result.RECEIPT_DIRECTORY / f".{producer}.lease").exists())
                run.assert_not_called()

    def test_all_fixed_profiles_release_lease_before_recovery(self) -> None:
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            for case in ("missing", "tampered", "changed"):
                with self.subTest(producer=producer, case=case):
                    receipt = self.prepare_profile_receipt(producer)
                    before = identity_report(producer=producer)
                    after = identity_report(producer=producer, source_manifest="9" * 64)
                    if case == "missing":
                        receipt.unlink()
                    elif case == "tampered":
                        receipt.write_bytes(receipt.read_bytes() + b" ")

                    def rerun(repo: Path, profile: str) -> dict[str, object]:
                        self.assertFalse((repo / result.RECEIPT_DIRECTORY / f".{profile}.lease").exists())
                        return {"producer": profile, "valid": True, "executedGroups": 1}

                    reports = [before, after] if case == "changed" else [before]
                    with (
                        patch.object(identity_collector, "collect_identity_report", side_effect=reports),
                        patch.object(cache_cli, "run_current", side_effect=rerun) as run,
                    ):
                        report = cache_cli.ensure_current(self.root, producer)
                    self.assertTrue(report["recovered"])
                    self.assertEqual(report["executedGroups"], 1)
                    self.assertEqual("reuseAttempt" in report, producer == pilot.PROFILE)
                    run.assert_called_once_with(self.root, producer)

    def test_pilot_diagnostic_rejects_unexpected_fields(self) -> None:
        producer = "runtime-unused-tool-fingerprint"
        snapshot = identity_report(producer=producer)
        snapshot["diagnostic"] = {"secret": "private-fixture"}
        with self.assertRaisesRegex(result.RuntimeScriptResultError, "diagnostic shape"):
            cache_cli._pilot_diagnostic(snapshot)

    def test_pilot_diagnostic_accepts_printable_environment_names_without_values(self) -> None:
        snapshot = identity_report(producer="runtime-unused-tool-fingerprint")
        diagnostic = cast(dict[str, object], snapshot["diagnostic"])
        diagnostic["environmentNames"] = ["PATH", "fixture-name"]
        self.assertEqual(cache_cli._pilot_diagnostic(snapshot)["environmentNames"],
                         ["PATH", "fixture-name"])

    def test_pilot_diagnostic_rejects_unsafe_environment_names(self) -> None:
        for name in ("", "bad\nname", "bad\x00name", "name=value"):
            with self.subTest(name=name):
                snapshot = identity_report(producer="runtime-unused-tool-fingerprint")
                diagnostic = cast(dict[str, object], snapshot["diagnostic"])
                diagnostic["environmentNames"] = [name]
                with self.assertRaisesRegex(result.RuntimeScriptResultError, "diagnostic fields"):
                    cache_cli._pilot_diagnostic(snapshot)

    def test_pilot_key_preserves_stdout_and_projects_only_safe_fields(self) -> None:
        producer = "runtime-unused-tool-fingerprint"
        snapshot = identity_report(producer=producer)
        snapshot["privateField"] = "private-fixture"
        epoch = "9" * 64
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.dict(os.environ, {"KRR_RUNTIME_SCRIPT_KEY_DIAGNOSTICS": "1"}),
            patch.object(identity_collector, "collect_identity_report", return_value=snapshot) as collect,
            patch.object(local_anchor, "prepare", return_value=epoch),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            exit_code = cache_cli.main(["key", "--repo", str(self.root), "--producer", producer])
        fingerprint = hashlib.sha256(
            f"krr-runtime-script-key-v1\0{IDENTITY}\0{epoch}".encode()
        ).hexdigest()
        self.assertEqual(exit_code, 0)
        expected = {
            "schema": "krr-runtime-script-key-v1", "producer": producer,
            "fingerprint": fingerprint,
        }
        self.assertEqual(stdout.getvalue(), json.dumps(expected, sort_keys=True, separators=(",", ":")) + "\n")
        self.assertEqual(stderr.getvalue(), "")
        directory = self.root / result.RECEIPT_DIRECTORY / "key-diagnostics"
        files = list(directory.glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
        self.assertEqual(files[0].stat().st_mode & 0o777, 0o600)
        contents = files[0].read_text()
        projection = json.loads(contents)
        self.assertEqual(set(projection), {"schema", "identity", "diagnostic"})
        self.assertEqual(projection["identity"], cache_cli._pilot_identity_digests(snapshot))
        self.assertEqual(projection["diagnostic"], snapshot["diagnostic"])
        self.assertNotIn("private-fixture", contents)
        self.assertNotIn(epoch, contents)
        collect.assert_called_once_with(self.root, producer)

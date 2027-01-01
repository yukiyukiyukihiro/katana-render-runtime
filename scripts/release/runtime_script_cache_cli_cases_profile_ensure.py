from __future__ import annotations
import script_cache_validation
import script_identity_facts
import script_identity_model
import script_tool_facts
from pathlib import Path
from typing import cast
from unittest.mock import patch
import runtime_script_definitions_inputs as definitions
import runtime_script_cache_cli as cache_cli
import runtime_script_identity as identity_collector
import runtime_script_producer as producer_runner
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
import runtime_script_result_verify as result_verify
from runtime_script_cache_cli_cases_support import RECIPE, SOURCE_INPUTS, SOURCE_MANIFEST, TOOLS, identity_report
import runtime_script_cache_cli_cases_run_ensure_fixture


class ProfileEnsureCases(runtime_script_cache_cli_cases_run_ensure_fixture.RunEnsureFixture):
    def test_pilot_reuse_holds_lease_and_executes_no_groups(self) -> None:
        producer = "runtime-unused-tool-fingerprint"
        identity = identity_report(producer=producer)
        lease = self.root / "lease"
        with (
            patch.object(producer_runner, "_lease", return_value=(lease, 1, 2)),
            patch.object(producer_runner, "_release_lease") as release,
            patch.object(identity_collector, "collect_identity_report", return_value=identity),
            patch.object(script_cache_validation, "_validate_report", return_value={"valid": True}),
            patch.object(cache_cli, "run_current") as run,
        ):
            report = cache_cli.ensure_current(self.root, producer)
        self.assertEqual(report["executedGroups"], 0)
        self.assertFalse(report["recovered"])
        self.assertEqual(report["diagnostic"], identity["diagnostic"])
        release.assert_called_once_with(lease, 1, 2)
        run.assert_not_called()

    def test_definitions_collected_identity_reuses_real_receipt(self) -> None:
        producer = definitions.PROFILE
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with (patch.object(script_identity_model, "_source_state", return_value=(SOURCE_MANIFEST, SOURCE_INPUTS)),
              patch.object(script_identity_facts, "_pilot_facts", return_value=("8" * 64, {"scope": "pilot"})),
              patch.object(script_tool_facts, "_tool_fingerprint",
                           side_effect=identity_collector._CollectionFailure("unavailable")),
              patch.object(definitions, "collect", return_value="7" * 64),
              patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
              patch.object(cache_cli, "run_current") as run):
            collected = identity_collector.collect_identity_report(self.root, producer)
            identity = collected["identitySha256"]
            self.assertIsInstance(identity, str)
            if not isinstance(identity, str):
                raise AssertionError("identity unavailable")
            self.prepare_profile_receipt(producer, identity)
            report = cache_cli.ensure_current(self.root, producer)
        self.assertEqual(collected["sourceInputScope"], definitions.SEMANTIC_SCOPE)
        self.assertEqual(report["executedGroups"], 0)
        self.assertFalse(report["recovered"])
        run.assert_not_called()
        self.assert_no_profile_leases()

    def test_semantic_scope_is_restricted_to_definitions_profile(self) -> None:
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            if producer == definitions.PROFILE:
                continue
            with self.subTest(producer=producer):
                report = identity_report(producer=producer)
                report["sourceInputScope"] = definitions.SEMANTIC_SCOPE
                with self.assertRaisesRegex(result.RuntimeScriptResultError, "identity is unavailable"):
                    cache_cli._validate_report(self.root, producer, report)
        invalid_scopes: tuple[object, ...] = ("unknown-scope", [], None)
        for scope in invalid_scopes:
            with self.subTest(scope=scope):
                report = identity_report(producer=definitions.PROFILE)
                report["sourceInputScope"] = scope
                with self.assertRaisesRegex(result.RuntimeScriptResultError, "identity is unavailable"):
                    cache_cli._validate_report(self.root, definitions.PROFILE, report)

    def test_ensure_all_reuses_stable_receipts_under_profile_leases(self) -> None:
        reports = self.prepare_all_profile_receipts()
        original_verify = result_verify.verify_receipt
        verified: list[str] = []

        def verify(repo: Path, producer: str, identity: str, epoch: str,
                   receipt: Path) -> dict[str, object]:
            self.assertTrue((repo / result.RECEIPT_DIRECTORY / f".{producer}.lease").is_file())
            verified_receipt = original_verify(repo, producer, identity, epoch, receipt)
            verified.append(producer)
            return verified_receipt

        with (
            patch.object(identity_collector, "collect_fixed_leaf_identity_reports", return_value=reports),
            patch.object(result_verify, "verify_receipt", side_effect=verify),
            patch.object(cache_cli, "run_current") as run,
        ):
            report = cache_cli.ensure_all(self.root)
        self.assertFalse(report["recovered"])
        self.assertCountEqual(verified, list(profiles.RUNTIME_SCRIPT_PROFILES) * 2)
        validated = cast(list[dict[str, object]], report["producers"])
        self.assertCountEqual([row["producer"] for row in validated], profiles.RUNTIME_SCRIPT_PROFILES)
        self.assertEqual(len(validated), len(profiles.RUNTIME_SCRIPT_PROFILES))
        self.assertTrue(all(row["valid"] is True for row in validated))
        run.assert_not_called()
        self.assert_no_profile_leases()

    def test_ensure_all_rejects_active_profile_owner_without_leaking_leases(self) -> None:
        reports = self.prepare_all_profile_receipts()
        producer = sorted(profiles.RUNTIME_SCRIPT_PROFILES)[-1]
        lease, device, inode = producer_runner._lease(self.root, producer)
        try:
            with (
                patch.object(identity_collector, "collect_fixed_leaf_identity_reports", return_value=reports),
                patch.object(cache_cli, "run_current") as run,
                self.assertRaises(producer_runner.RuntimeScriptProducerError),
            ):
                cache_cli.ensure_all(self.root)
            run.assert_not_called()
            self.assertTrue(lease.is_file())
            self.assert_no_profile_leases(except_producer=producer)
        finally:
            producer_runner._release_lease(lease, device, inode)
        self.assert_no_profile_leases()

    def test_ensure_all_rejects_changed_source_or_tool_during_reuse(self) -> None:
        for changed in ("source", "tools"):
            with self.subTest(changed=changed):
                before = self.prepare_all_profile_receipts()
                after = dict(before)
                producer = sorted(profiles.RUNTIME_SCRIPT_PROFILES)[-1]
                after[producer] = identity_report(
                    "7" * 64,
                    producer=producer,
                    input_digest="8" * 64,
                    source_manifest="9" * 64 if changed == "source" else SOURCE_MANIFEST,
                    source_inputs="9" * 64 if changed == "source" else SOURCE_INPUTS,
                    tools="9" * 64 if changed == "tools" else TOOLS,
                )
                with (
                    patch.object(identity_collector, "collect_fixed_leaf_identity_reports", side_effect=[before, after]),
                    patch.object(cache_cli, "run_current", side_effect=result.RuntimeScriptResultError("recovery required")),
                    self.assertRaises(result.RuntimeScriptResultError),
                ):
                    cache_cli.ensure_all(self.root)
                self.assert_no_profile_leases()

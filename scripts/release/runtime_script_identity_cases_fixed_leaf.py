from __future__ import annotations
import script_identity_model
import script_tool_facts
import tempfile
from pathlib import Path
from unittest.mock import patch
import runtime_script_identity as identity
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
from runtime_script_identity_cases_support import INPUT, OTHER_SOURCE, RECIPE, SOURCE, SOURCE_INPUTS
import runtime_script_identity_cases_runtime_script_identity_fixture


class FixedLeafCases(runtime_script_identity_cases_runtime_script_identity_fixture.RuntimeScriptIdentityFixture):
    def test_fixed_leaf_collection_shares_source_and_tool_stability_reads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            recipes = {
                producer: recipe_reader.RuntimeScriptRecipe(
                    profiles.producer_recipe(producer), RECIPE, ()
                )
                for producer in profiles.RUNTIME_SCRIPT_PROFILES
            }
            with (
                patch.object(
                    script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2
                ) as source,
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}) as tool,
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    side_effect=lambda _repo, producer: recipes[producer],
                ),
            ):
                reports = identity.collect_fixed_leaf_identity_reports(
                    Path(directory).resolve()
                )
        self.assertEqual(set(reports), set(profiles.RUNTIME_SCRIPT_PROFILES))
        self.assertTrue(all(report["cacheable"] for report in reports.values()))
        self.assertEqual(source.call_count, 2)
        self.assertEqual(tool.call_count, 2)

    def test_fixed_leaf_collection_fails_closed_for_stale_source_and_cross_profile_recipe(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(
                    script_identity_model,
                    "_source_state",
                    side_effect=[(SOURCE, SOURCE_INPUTS), (OTHER_SOURCE, SOURCE_INPUTS)],
                ),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    side_effect=lambda _repo, producer: recipe_reader.RuntimeScriptRecipe(
                        profiles.producer_recipe(producer), RECIPE, ()
                    ),
                ),
            ):
                reports = identity.collect_fixed_leaf_identity_reports(
                    Path(directory).resolve()
                )
        self.assertEqual(set(reports), set(profiles.RUNTIME_SCRIPT_PROFILES))
        self.assertEqual(
            {report["missReasons"][0] for report in reports.values()},
            {"source_changed_during_collection"},
        )

    def test_fixed_leaf_collection_rejects_cross_profile_recipe_before_after_reads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    return_value=recipe_reader.RuntimeScriptRecipe(
                        profiles.producer_recipe("runtime-unused-fragment-loader"), RECIPE, ()
                    ),
                ),
            ):
                reports = identity.collect_fixed_leaf_identity_reports(
                    Path(directory).resolve()
                )
        self.assertEqual(
            {report["missReasons"][0] for report in reports.values()},
            {"recipe_profile_mismatch"},
        )

    def test_fixed_leaf_report_matches_single_profile_collection(self) -> None:
        producer = "runtime-unused-fragment-loader"
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            recipe = recipe_reader.RuntimeScriptRecipe(
                profiles.producer_recipe(producer), RECIPE, ()
            )
            with (
                patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2),
                patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
            ):
                single = identity.collect_identity_report(repo, producer)
            with (
                patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    side_effect=lambda _repo, leaf: recipe_reader.RuntimeScriptRecipe(
                        profiles.producer_recipe(leaf), RECIPE, ()
                    ),
                ),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
            ):
                fixed = identity.collect_fixed_leaf_identity_reports(repo)[producer]
        self.assertEqual(fixed, single)

    def test_rust_host_fingerprint_requires_private_digest_only_schema(self) -> None:
        cases = (
            (None, "rust_facts_host_shape_unsupported"),
            ({"schema": "unknown", "fingerprint": INPUT}, "rust_facts_host_shape_unsupported"),
            (
                {"schema": "krr-rust-facts-host-fingerprint-v1", "fingerprint": "secret"},
                "rust_facts_host_shape_unsupported",
            ),
            (
                {
                    "schema": "krr-rust-facts-host-fingerprint-v1",
                    "fingerprint": INPUT,
                    "metadata": "must not leak",
                },
                "rust_facts_host_shape_unsupported",
            ),
        )
        for payload, reason in cases:
            with self.subTest(payload=payload), patch.object(script_identity_model, "_run_json", return_value=payload):
                with self.assertRaises(identity._CollectionFailure) as raised:
                    identity._rust_host_fingerprint(Path("/repo"))
            self.assertEqual(raised.exception.reason, reason)

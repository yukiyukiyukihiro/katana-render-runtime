from __future__ import annotations
import script_identity_facts
import script_identity_model
import script_tool_facts
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
import runtime_script_identity as identity
import runtime_script_definitions_inputs as definitions
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_tool_fingerprint_inputs as pilot
from runtime_script_identity_cases_support import REAL_PILOT_FACTS, RECIPE, SOURCE, SOURCE_INPUTS
import runtime_script_identity_cases_runtime_script_identity_fixture


class ExecutionSnapshotCases(runtime_script_identity_cases_runtime_script_identity_fixture.RuntimeScriptIdentityFixture):
    def test_definitions_execution_and_reuse_use_the_same_reviewed_inputs_without_broad_tools(self) -> None:
        producer = definitions.PROFILE
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                  patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
                  patch.object(script_tool_facts, "_tool_fingerprint",
                               side_effect=identity._CollectionFailure("rust_facts_host_unavailable")) as broad):
                execution = identity.collect_execution_snapshot(repo, producer)
                reuse = identity.collect_identity_report(repo, producer)
        self.assertTrue(execution["cacheable"])
        self.assertEqual(execution, reuse)
        self.assertEqual(reuse["sourceInputScope"], definitions.SEMANTIC_SCOPE)
        broad.assert_not_called()

    def test_definitions_unreviewed_input_uses_full_source_identity(self) -> None:
        producer = definitions.PROFILE
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            with (patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                  patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
                  patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
                  patch.object(definitions, "collect", side_effect=["7" * 64, "7" * 64,
                                                                    ValueError("changed"), ValueError("changed")])):
                reviewed = identity.collect_identity_report(Path(directory).resolve(), producer)
                report = identity.collect_identity_report(Path(directory).resolve(), producer)
        self.assertTrue(report["cacheable"])
        self.assertEqual(report["sourceInputScope"], "krr-native-coverage-source-inputs-v1")
        self.assertEqual(report["sourceInputsSha256"], SOURCE_INPUTS)
        self.assertNotEqual(report["identitySha256"], reviewed["identitySha256"])

    def test_pilot_missing_inputs_fail_closed(self) -> None:
        producer = "runtime-unused-tool-fingerprint"
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                patch.object(script_identity_facts, "_pilot_facts", side_effect=identity._CollectionFailure("tool_profile_inputs_unavailable")),
            ):
                report = identity.collect_identity_report(Path(directory).resolve(), producer)
        self.assertFalse(report["cacheable"])
        self.assertEqual(report["missReasons"], ["tool_profile_inputs_unavailable"])

    def test_pilot_facts_bind_python_context_and_reject_unadmitted_inventory(self) -> None:
        candidate = {"schema": pilot.SCHEMA, "profile": pilot.PROFILE,
                     "admission": "candidate-only", "cacheable": False,
                     "inputsCollected": True, "inventorySha256": "8" * 64,
                     "componentDigests": {"semanticEnvironment": "7" * 64},
                     "semanticEnvironmentNames": ["PATH"]}
        tool = {"schema": "krr-runtime-bundle-tool-fingerprint-v1", "tools": {}, "environment": []}
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.object(pilot, "collect", return_value=candidate),
                patch.object(script_identity_model, "_run_json", return_value=tool),
                patch.object(script_tool_facts, "_python_context", side_effect=[{"pythonVersion": "one"}, {"pythonVersion": "two"}]),
            ):
                first = REAL_PILOT_FACTS(repo)
                second = REAL_PILOT_FACTS(repo)
            self.assertNotEqual(first[1], second[1])
            with patch.object(pilot, "collect", return_value={**candidate, "admission": "unknown"}):
                with self.assertRaises(identity._CollectionFailure):
                    REAL_PILOT_FACTS(repo)

    def test_loader_override_is_rejected_before_spawning_tool(self) -> None:
        with (
            patch.dict(os.environ, {"LD_PRELOAD": "private-fixture"}),
            patch.object(subprocess, "run") as run,
        ):
            with self.assertRaises(identity._CollectionFailure) as error:
                identity._run_json(Path("/fixture"), ["bun"], "tool_unavailable")
        self.assertEqual(error.exception.reason, "unsupported_loader_override")
        run.assert_not_called()

    def test_execution_snapshot_reads_each_fact_once_and_matches_single_identity(self) -> None:
        producer = "runtime-unused-fragment-loader"
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.object(
                    script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)
                ) as source,
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}) as tool,
                patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
            ):
                snapshot = identity.collect_execution_snapshot(repo, producer)
            with (
                patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
                patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
            ):
                stable = identity.collect_identity_report(repo, producer)
        self.assertEqual(snapshot, stable)
        self.assertTrue(snapshot["cacheable"])
        self.assertEqual(source.call_count, 1)
        self.assertEqual(tool.call_count, 1)

    def test_execution_snapshot_rejects_unknown_profile_before_reading_facts(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.object(
            script_identity_model, "_source_state"
        ) as source:
            report = identity.collect_execution_snapshot(
                Path(directory).resolve(), "unknown-runtime-producer"
            )
        self.assertFalse(report["cacheable"])
        self.assertEqual(report["missReasons"], ["unknown_profile"])
        source.assert_not_called()

    def test_execution_snapshot_fails_closed_when_tool_context_is_unavailable(self) -> None:
        producer = "runtime-unused-fragment-loader"
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                patch.object(
                    script_tool_facts,
                    "_tool_fingerprint",
                    side_effect=identity._CollectionFailure("tool_fingerprint_unavailable"),
                ),
                patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
            ):
                report = identity.collect_execution_snapshot(Path(directory).resolve(), producer)
        self.assertFalse(report["cacheable"])
        self.assertEqual(report["missReasons"], ["tool_fingerprint_unavailable"])

    def test_execution_snapshot_rejects_cross_profile_recipe(self) -> None:
        producer = "runtime-unused-fragment-loader"
        recipe = recipe_reader.RuntimeScriptRecipe(
            profiles.producer_recipe("runtime-unused-check"), RECIPE, ()
        )
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
                patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
            ):
                report = identity.collect_execution_snapshot(Path(directory).resolve(), producer)
        self.assertFalse(report["cacheable"])
        self.assertEqual(report["missReasons"], ["recipe_profile_mismatch"])

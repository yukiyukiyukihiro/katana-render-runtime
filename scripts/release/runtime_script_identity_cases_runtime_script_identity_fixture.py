from __future__ import annotations
import script_identity_facts
import script_identity_model
import script_tool_facts
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import runtime_script_identity as identity
import runtime_script_definitions_inputs as definitions
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_tool_fingerprint_inputs as pilot
from runtime_script_identity_cases_support import INPUT, PRODUCER, RECIPE, SOURCE, SOURCE_INPUTS, TOOLS


class RuntimeScriptIdentityFixture(unittest.TestCase):
    def setUp(self) -> None:
        pilot_patch = patch.object(script_identity_facts, "_pilot_facts", return_value=("8" * 64, {"scope": "pilot"}))
        pilot_patch.start()
        self.addCleanup(pilot_patch.stop)
        definitions_patch = patch.object(definitions, "collect", return_value="7" * 64)
        definitions_patch.start()
        self.addCleanup(definitions_patch.stop)

    def _fixed_reports(self) -> dict[str, identity.IdentityReport]:
        reports: dict[str, identity.IdentityReport] = {}
        for producer in profiles.RUNTIME_SCRIPT_PROFILES:
            report = identity._miss(producer, "fixture_miss")
            report["sourceManifestSha256"] = SOURCE
            report["sourceInputsSha256"] = SOURCE_INPUTS
            report["sourceInputScope"] = (
                pilot.SEMANTIC_SCOPE
                if producer == pilot.PROFILE
                else "krr-native-coverage-source-inputs-v1"
            )
            report["recipeSha256"] = RECIPE
            report["toolEnvironmentSha256"] = TOOLS
            report["inputSha256"] = INPUT
            report["identitySha256"] = SOURCE
            report["moonTaskHash"] = RECIPE
            if producer == pilot.PROFILE:
                report["diagnostic"] = {
                    "inputComponents": {"semanticEnvironment": TOOLS},
                    "environmentNames": ["MOON_COLOR"],
                    "runtimeTool": RECIPE,
                    "pythonContext": INPUT,
                }
            reports[producer] = report
        return reports

    def _collect_for_source_state(self, state: tuple[str, str]) -> identity.IdentityReport:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.dict(os.environ, {}, clear=True),
                patch.object(script_identity_model, "_source_state", side_effect=[state, state]),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    return_value=recipe_reader.RuntimeScriptRecipe(
                        profiles.producer_recipe(PRODUCER), RECIPE, ()
                    ),
                ),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
            ):
                return identity.collect_identity_report(repo, PRODUCER)

    def _collect_for_task(self, task_id: str) -> identity.IdentityReport:
        moon_hash = SOURCE if task_id == "krr:leaf" else RECIPE
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.dict(
                    os.environ,
                    {"MOON_TASK_ID": task_id, "MOON_TASK_HASH": moon_hash},
                    clear=True,
                ),
                patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    return_value=recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(PRODUCER), RECIPE, ()),
                ),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
            ):
                return identity.collect_identity_report(Path(directory).resolve(), PRODUCER)

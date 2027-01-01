from __future__ import annotations
import script_identity_model
import script_tool_facts
import io
import json
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
import runtime_script_identity as identity
import runtime_script_definitions_inputs as definitions
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_tool_fingerprint_inputs as pilot
from runtime_script_identity_cases_support import INPUT, OTHER_INPUTS, OTHER_SOURCE, PRODUCER, RECIPE, SOURCE, SOURCE_INPUTS, TOOLS
import runtime_script_identity_cases_runtime_script_identity_fixture


class CliIdentityCases(runtime_script_identity_cases_runtime_script_identity_fixture.RuntimeScriptIdentityFixture):
    def test_quality_profiles_share_execution_and_reuse_identity_without_broad_host(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS)),
                  patch.object(script_tool_facts, "_runtime_bundle_fingerprint", return_value={"tools": {}}),
                  patch.object(script_tool_facts, "_python_context", return_value={"python": "fixed"}),
                  patch.object(script_tool_facts, "_quality_fingerprint", return_value=TOOLS) as quality,
                  patch.object(script_tool_facts, "_tool_fingerprint",
                               side_effect=identity._CollectionFailure("rust_facts_host_unavailable")) as broad):
                for producer in profiles.QUALITY_SCRIPT_PROFILES:
                    recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
                    with patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe):
                        execution = identity.collect_execution_snapshot(repo, producer)
                        reuse = identity.collect_identity_report(repo, producer)
                        quality.return_value = INPUT
                        changed = identity.collect_identity_report(repo, producer)
                        quality.return_value = TOOLS
                    self.assertTrue(execution["cacheable"])
                    self.assertEqual(execution, reuse)
                    self.assertNotEqual(reuse["identitySha256"], changed["identitySha256"])
                broad.assert_not_called()

    def test_quality_fingerprint_rejects_changed_inputs_or_source(self) -> None:
        root = Path("/fixture")
        with (patch.object(pilot, "collect_quality_inputs", side_effect=["first", "second"]),
              patch.object(script_identity_model, "_source_state", return_value=(SOURCE, SOURCE_INPUTS))):
            with self.assertRaisesRegex(identity._CollectionFailure, "quality_inputs_unavailable"):
                identity._quality_fingerprint(root, (SOURCE, SOURCE_INPUTS))
        with (patch.object(pilot, "collect_quality_inputs", return_value="same"),
              patch.object(script_identity_model, "_source_state", return_value=(OTHER_SOURCE, SOURCE_INPUTS))):
            with self.assertRaisesRegex(identity._CollectionFailure, "quality_inputs_unavailable"):
                identity._quality_fingerprint(root, (SOURCE, SOURCE_INPUTS))

    def test_all_cli_emits_each_fixed_report_without_changing_it(self) -> None:
        reports = self._fixed_reports()
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.object(
                    identity,
                    "collect_fixed_leaf_identity_reports",
                    return_value=reports,
                ) as collect,
                redirect_stdout(output),
            ):
                status = identity.main(["--repo", str(repo), "--all"])
        self.assertEqual(status, 0)
        collect.assert_called_once_with(repo)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["schema"], "krr-runtime-script-identities-v1")
        self.assertEqual(
            [report["producer"] for report in payload["identities"]],
            list(profiles.RUNTIME_SCRIPT_PROFILES),
        )
        self.assertEqual(
            payload["identities"],
            [reports[name] for name in profiles.RUNTIME_SCRIPT_PROFILES],
        )

    def test_all_cli_rejects_missing_unknown_and_mismatched_reports(self) -> None:
        reports = self._fixed_reports()
        leaf_producer = next(iter(profiles.RUNTIME_SCRIPT_PROFILES))
        missing = {name: report for name, report in reports.items() if name != leaf_producer}
        unknown_report = identity._miss("unknown-producer", "fixture")
        unknown = {**reports, "unknown-producer": unknown_report}
        mismatched_report = {**reports[leaf_producer], "producer": "unknown-producer"}
        mismatched = {**reports, leaf_producer: mismatched_report}
        for value in (missing, unknown, mismatched):
            with self.subTest(producers=tuple(value)):
                with self.assertRaises(identity._CollectionFailure):
                    identity._fixed_leaf_identity_envelope(value)

    def test_cli_requires_exactly_one_selection_mode(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            for selection in ([], ["--all", "--producer", PRODUCER]):
                with self.subTest(selection=selection), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        identity.main(["--repo", str(repo), *selection])
                self.assertEqual(error.exception.code, 2)

    def test_single_producer_cli_keeps_existing_output(self) -> None:
        report = identity._miss(PRODUCER, "single_producer_fixture")
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.object(
                    identity,
                    "collect_identity_report",
                    return_value=report,
                ) as collect,
                patch.object(identity, "collect_fixed_leaf_identity_reports") as collect_all,
                redirect_stdout(output),
            ):
                status = identity.main(["--repo", str(repo), "--producer", PRODUCER])
        self.assertEqual(status, 0)
        collect.assert_called_once_with(repo, PRODUCER)
        collect_all.assert_not_called()
        self.assertEqual(json.loads(output.getvalue()), report)

    def test_pilot_identity_ignores_unrelated_source_digest_but_keeps_provenance(self) -> None:
        producer = "runtime-unused-tool-fingerprint"
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2
                             + [(OTHER_SOURCE, OTHER_INPUTS)] * 2),
                patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
            ):
                first = identity.collect_identity_report(repo, producer)
                second = identity.collect_identity_report(repo, producer)
        self.assertTrue(first["cacheable"])
        self.assertEqual(first["sourceInputScope"], pilot.SEMANTIC_SCOPE)
        self.assertEqual(first["identitySha256"], second["identitySha256"])
        self.assertNotEqual(first["sourceManifestSha256"], second["sourceManifestSha256"])

    def test_definitions_identity_excludes_unrelated_source_but_binds_reviewed_inputs(self) -> None:
        producer = definitions.PROFILE
        recipe = recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(producer), RECIPE, ())
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2
                               + [(OTHER_SOURCE, OTHER_INPUTS)] * 4),
                  patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
                  patch.object(recipe_reader, "read_runtime_script_recipe", return_value=recipe),
                  patch.object(definitions, "collect", side_effect=["7" * 64] * 4 + ["6" * 64] * 2)):
                first = identity.collect_identity_report(repo, producer)
                unrelated = identity.collect_identity_report(repo, producer)
                relevant = identity.collect_identity_report(repo, producer)
        self.assertEqual(first["sourceInputScope"], definitions.SEMANTIC_SCOPE)
        self.assertEqual(first["identitySha256"], unrelated["identitySha256"])
        self.assertNotEqual(first["sourceManifestSha256"], unrelated["sourceManifestSha256"])
        self.assertNotEqual(unrelated["identitySha256"], relevant["identitySha256"])

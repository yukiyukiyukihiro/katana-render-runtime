from __future__ import annotations
import script_identity_model
import script_tool_facts
import tempfile
from pathlib import Path
from unittest.mock import patch
import runtime_script_identity as identity
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
from runtime_script_identity_cases_support import OTHER_INPUTS, OTHER_SOURCE, PRODUCER, RECIPE, SOURCE, SOURCE_INPUTS
import runtime_script_identity_cases_runtime_script_identity_fixture


class ChangeSourceCases(runtime_script_identity_cases_runtime_script_identity_fixture.RuntimeScriptIdentityFixture):
    def test_ledger_only_change_keeps_cache_identity_and_reports_full_source(self) -> None:
        first = self._collect_for_source_state((SOURCE, SOURCE_INPUTS))
        changed_ledger = self._collect_for_source_state((OTHER_SOURCE, SOURCE_INPUTS))

        self.assertEqual(first["sourceInputsSha256"], SOURCE_INPUTS)
        self.assertEqual(changed_ledger["sourceInputsSha256"], SOURCE_INPUTS)
        self.assertEqual(first["sourceManifestSha256"], SOURCE)
        self.assertEqual(changed_ledger["sourceManifestSha256"], OTHER_SOURCE)
        self.assertEqual(first["inputSha256"], changed_ledger["inputSha256"])
        self.assertEqual(first["identitySha256"], changed_ledger["identitySha256"])

    def test_non_ledger_source_change_invalidates_cache_identity(self) -> None:
        first = self._collect_for_source_state((SOURCE, SOURCE_INPUTS))
        changed_source = self._collect_for_source_state((OTHER_SOURCE, OTHER_INPUTS))

        self.assertNotEqual(first["sourceInputsSha256"], changed_source["sourceInputsSha256"])
        self.assertNotEqual(first["inputSha256"], changed_source["inputSha256"])
        self.assertNotEqual(first["identitySha256"], changed_source["identitySha256"])

    def test_moon_task_metadata_does_not_change_semantic_identity(self) -> None:
        reports = [self._collect_for_task(task_id) for task_id in ("krr:leaf", "krr:aggregate")]
        self.assertTrue(all(report["cacheable"] for report in reports))
        self.assertEqual(reports[0]["identitySha256"], reports[1]["identitySha256"])
        self.assertNotEqual(reports[0]["moonTaskHash"], reports[1]["moonTaskHash"])

    def test_source_change_during_collection_is_a_miss(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(
                    script_identity_model,
                    "_source_state",
                    side_effect=[(SOURCE, SOURCE_INPUTS), (OTHER_SOURCE, SOURCE_INPUTS)],
                ),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    return_value=recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(PRODUCER), RECIPE, ()),
                ),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
            ):
                report = identity.collect_identity_report(Path(directory).resolve(), PRODUCER)
        self.assertFalse(report["cacheable"])
        self.assertEqual(report["missReasons"], ["source_changed_during_collection"])
        self.assertIsNone(report["identitySha256"])

    def test_unknown_producer_is_a_miss_without_running_collectors(self) -> None:
        with patch.object(script_identity_model, "_source_state") as manifest:
            report = identity.collect_identity_report(Path.cwd(), "unknown")
        self.assertEqual(report["missReasons"], ["unknown_profile"])
        manifest.assert_not_called()

    def test_source_state_delegates_to_existing_canonical_helper(self) -> None:
        state = {"sourceDigest": SOURCE, "coverageInputDigest": SOURCE_INPUTS}
        with patch(
            'native_coverage_local_result._source_state', return_value=state
        ) as load:
            self.assertEqual(identity._source_state(Path("/repo")), (SOURCE, SOURCE_INPUTS))
        load.assert_called_once_with(Path("/repo"))

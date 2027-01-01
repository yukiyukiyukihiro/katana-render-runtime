from __future__ import annotations
import script_identity_model
import script_tool_facts
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
import runtime_script_identity as identity
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
from runtime_script_identity_cases_support import INPUT, PRODUCER, RECIPE, SOURCE, SOURCE_INPUTS, TOOLS
import runtime_script_identity_cases_runtime_script_identity_fixture


class DigestFingerprintCases(runtime_script_identity_cases_runtime_script_identity_fixture.RuntimeScriptIdentityFixture):
    def test_mathjax_evidence_fingerprint_requires_private_digest_only_schema(self) -> None:
        cases = (
            None,
            {"schema": "unknown", "fingerprint": INPUT},
            {"schema": "krr-mathjax-evidence-fingerprint-v1", "fingerprint": "secret"},
            {
                "schema": "krr-mathjax-evidence-fingerprint-v1",
                "fingerprint": INPUT,
                "metadata": "must not leak",
            },
        )
        for payload in cases:
            with self.subTest(payload=payload), patch.object(script_identity_model, "_run_json", return_value=payload):
                with self.assertRaises(identity._CollectionFailure) as raised:
                    identity._mathjax_evidence_fingerprint(Path("/repo"))
            self.assertEqual(raised.exception.reason, "mathjax_evidence_shape_unsupported")

    def test_rust_host_fingerprint_is_added_as_a_digest_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            prepared = repo / identity.PREPARED_RUNTIME
            prepared.parent.mkdir(parents=True)
            prepared.write_bytes(b"prepared")
            with (
                patch.object(
                    script_identity_model,
                    "_run_json",
                    side_effect=[
                        {"schema": "krr-runtime-bundle-tool-fingerprint-v1", "tools": {}, "environment": []},
                        {
                            "schema": "krr-rust-facts-host-fingerprint-v1",
                            "fingerprint": INPUT,
                        },
                        {
                            "schema": "krr-mathjax-evidence-fingerprint-v1",
                            "fingerprint": INPUT,
                        },
                    ],
                ),
                patch.object(script_identity_model, "_digest_bytes", return_value=TOOLS),
            ):
                fingerprint = identity._tool_fingerprint(repo)
        self.assertEqual(fingerprint["rustFactsHostFingerprint"], INPUT)
        self.assertNotIn("metadata", fingerprint)

    def test_python_environment_digest_changes_without_exposing_environment_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            prepared = repo / identity.PREPARED_RUNTIME
            prepared.parent.mkdir(parents=True)
            prepared.write_bytes(b"prepared")
            tool_payloads = [
                {"schema": "krr-runtime-bundle-tool-fingerprint-v1", "tools": {}, "environment": []},
                {"schema": "krr-rust-facts-host-fingerprint-v1", "fingerprint": INPUT},
                {"schema": "krr-mathjax-evidence-fingerprint-v1", "fingerprint": INPUT},
            ]
            with patch.dict(os.environ, {"PYTHONPATH": "PYTHONPATH_SENTINEL_ONE"}):
                with patch.object(script_identity_model, "_run_json", side_effect=tool_payloads):
                    first = identity._tool_fingerprint(repo)
            with patch.dict(os.environ, {"PYTHONPATH": "PYTHONPATH_SENTINEL_TWO"}):
                with patch.object(script_identity_model, "_run_json", side_effect=tool_payloads):
                    second = identity._tool_fingerprint(repo)
        self.assertNotEqual(
            first["pythonEnvironmentSha256"], second["pythonEnvironmentSha256"]
        )
        for name in ("pythonEnvironmentSha256", "pythonFlagsSha256", "pythonSearchPathSha256"):
            value = first[name]
            self.assertIsInstance(value, str)
            assert isinstance(value, str)
            self.assertRegex(value, r"^[0-9a-f]{64}$")
        serialized = repr(first)
        self.assertNotIn("PYTHONPATH_SENTINEL_ONE", serialized)
        self.assertNotIn("PYTHONPATH_SENTINEL_TWO", serialized)

    def test_verified_tool_context_change_invalidates_collection(self) -> None:
        for field in ("mathjaxEvidenceFingerprint", "rustFactsHostFingerprint"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                with (
                    patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2),
                    patch.object(
                        recipe_reader,
                        "read_runtime_script_recipe",
                        return_value=recipe_reader.RuntimeScriptRecipe(
                            profiles.producer_recipe(PRODUCER), RECIPE, ()
                        ),
                    ),
                    patch.object(
                        script_tool_facts,
                        "_tool_fingerprint",
                        side_effect=[{field: INPUT}, {field: "e" * 64}],
                    ),
                ):
                    report = identity.collect_identity_report(Path(directory).resolve(), PRODUCER)
                self.assertFalse(report["cacheable"])
                self.assertEqual(report["missReasons"], ["source_changed_during_collection"])
                self.assertIsNone(report["identitySha256"])

    def test_identity_uses_single_input_digest_with_fixed_result_adapter(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            with (
                patch.dict(os.environ, {}, clear=True),
                patch.object(script_identity_model, "_source_state", side_effect=[(SOURCE, SOURCE_INPUTS)] * 2),
                patch.object(
                    recipe_reader,
                    "read_runtime_script_recipe",
                    return_value=recipe_reader.RuntimeScriptRecipe(profiles.producer_recipe(PRODUCER), RECIPE, ()),
                ),
                patch.object(script_tool_facts, "_tool_fingerprint", return_value={}),
            ):
                report = identity.collect_identity_report(repo, PRODUCER)
        self.assertTrue(report["cacheable"])
        self.assertEqual(report["recipeSha256"], RECIPE)
        input_digest = report["inputSha256"]
        final_identity = report["identitySha256"]
        self.assertIsNotNone(input_digest)
        self.assertIsNotNone(final_identity)
        assert input_digest is not None
        assert final_identity is not None
        expected_input = identity._canonical_digest(
            {
                "schema": "krr-runtime-script-producer-input-v2",
                "producer": PRODUCER,
                "sourceInputsSha256": SOURCE_INPUTS,
                "recipeSha256": RECIPE,
                "toolEnvironmentSha256": identity._canonical_digest({}),
            }
        )
        self.assertEqual(input_digest, expected_input)
        self.assertEqual(final_identity, result.build_identity(PRODUCER, input_digest))

from __future__ import annotations
import coverage_local_policy
import coverage_local_sources
import json
import os
import subprocess
from typing import cast
from unittest.mock import patch
import native_coverage_local_result as local_result
import native_coverage_local_result_cases_native_coverage_local_result_fixture


class SourceInputsCases(native_coverage_local_result_cases_native_coverage_local_result_fixture.NativeCoverageLocalResultFixture):
    def test_local_context_accepts_nextest_tool_identity(self) -> None:
        self.assertIn("cargoNextest", local_result.LOCAL_TOOL_KEYS)
        self.assertIn("cargoNextest", cast(dict[str, str], self.context["tools"]))

    def test_source_inputs_failure_preserves_exit_and_stderr(self) -> None:
        failed = subprocess.CompletedProcess(
            args=["bun", "run", "native-source-manifest.ts", "--coverage-inputs"],
            returncode=17,
            stdout="",
            stderr="manifest verification detail",
        )
        with (
            patch.object(subprocess, "run", return_value=failed),
            self.assertRaisesRegex(
                local_result.LocalCoverageError,
                r"exit 17: manifest verification detail",
            ),
        ):
            local_result._source_state(self.root)

    def test_source_inputs_require_exact_schema_and_sha256_fields(self) -> None:
        malformed = subprocess.CompletedProcess(
            args=["bun", "run", "native-source-manifest.ts", "--coverage-inputs"],
            returncode=0,
            stdout=json.dumps({
                "schema": local_result.SOURCE_INPUTS_SCHEMA,
                "sourceDigest": self.source_digest,
                "coverageInputDigest": "short",
            }),
            stderr="",
        )
        with (
            patch.object(subprocess, "run", return_value=malformed) as run,
            self.assertRaisesRegex(local_result.LocalCoverageError, "invalid shape"),
        ):
            local_result._source_state(self.root)
        self.assertEqual(run.call_args.args[0][-1], "--coverage-inputs")

    def test_full_source_digest_uses_default_manifest_mode(self) -> None:
        self.assertFalse(
            (self.root / "docs/quality-gate-improvement-tasks.md").exists()
        )
        manifest = {
            "schema": "krr-native-build-source-manifest-v1",
            "digest": self.source_digest,
            "files": [{"path": "src/lib.rs", "sha256": "b" * 64}],
        }
        completed = subprocess.CompletedProcess(
            args=["bun", "run", "native-source-manifest.ts", "--root", str(self.root)],
            returncode=0,
            stdout=json.dumps(manifest),
            stderr="",
        )
        with patch.object(subprocess, "run", return_value=completed) as run:
            self.assertEqual(local_result._source_digest(self.root), self.source_digest)
        self.assertNotIn("--coverage-inputs", run.call_args.args[0])

    def test_full_source_digest_rejects_malformed_manifest(self) -> None:
        valid = {
            "schema": "krr-native-build-source-manifest-v1",
            "digest": self.source_digest,
            "files": [{"path": "src/lib.rs", "sha256": "b" * 64}],
        }
        malformed_manifests = (
            {**valid, "schema": "wrong-schema"},
            {**valid, "digest": "short"},
            {**valid, "files": []},
            {**valid, "unexpected": True},
        )
        for manifest in malformed_manifests:
            with self.subTest(manifest=manifest):
                completed = subprocess.CompletedProcess(
                    args=[], returncode=0, stdout=json.dumps(manifest), stderr=""
                )
                with patch.object(subprocess, "run", return_value=completed):
                    with self.assertRaisesRegex(
                        local_result.LocalCoverageError, "invalid shape"
                    ):
                        local_result._source_digest(self.root)

    def test_identity_uses_coverage_inputs_but_not_full_source_digest(self) -> None:
        current_source = [self.source_state]
        with (
            patch.object(
                coverage_local_sources, "_source_state", side_effect=lambda _: current_source[0]
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            initial = local_result.local_key(self.root, "root")
            current_source[0] = {**self.source_state, "sourceDigest": "d" * 64}
            ledger_only = local_result.local_key(self.root, "root")
            self.assertEqual(initial["fingerprint"], ledger_only["fingerprint"])
            self.assertEqual(ledger_only["coverageInputDigest"], self.coverage_input_digest)
            self.assertNotIn("sourceDigest", ledger_only)

            current_source[0] = {
                **current_source[0],
                "sourceDigest": "e" * 64,
                "coverageInputDigest": "9" * 64,
            }
            changed_source = local_result.local_key(self.root, "root")
            self.assertNotEqual(initial["fingerprint"], changed_source["fingerprint"])

    def test_ledger_change_during_producer_rejects_finish(self) -> None:
        self.prepare_reports()
        current_source = [self.source_state]
        with (
            patch.object(
                coverage_local_sources, "_source_state", side_effect=lambda _: current_source[0]
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
            patch.dict(os.environ, {"MOON_TASK_ID": "krr:unit-test"}, clear=True),
        ):
            self.begin_producer("root")
            current_source[0] = {**self.source_state, "sourceDigest": "d" * 64}
            with self.assertRaisesRegex(
                local_result.LocalCoverageError, "inputs changed between begin and finish"
            ):
                local_result.local_finish(self.root, "root", 0)

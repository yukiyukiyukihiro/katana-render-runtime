from __future__ import annotations
import coverage_local_identity
import coverage_local_policy
import coverage_local_sources
import json
import os
from pathlib import Path
from typing import cast
from unittest.mock import patch
import native_coverage_local_anchor as local_anchor
import native_coverage_local_result as local_result
import native_coverage_result as coverage_result
import native_coverage_result_cases_support as fixture_helpers
import native_coverage_local_result_cases_native_coverage_local_result_fixture


class CollectionReceiptCases(native_coverage_local_result_cases_native_coverage_local_result_fixture.NativeCoverageLocalResultFixture):
    def test_moon_managed_begin_requires_a_matching_key_probe(self) -> None:
        self.prepare_reports()
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
            patch.dict(os.environ, {"MOON_TASK_ID": "krr:unit-test"}, clear=True),
        ):
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_begin(self.root, "root")
            local_result.local_key(self.root, "root")
            self.assertTrue(local_result.local_begin(self.root, "root")["started"])

    def test_nonzero_exit_and_invalid_coverage_never_create_receipt(self) -> None:
        self.prepare_reports()
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self.source_state
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_finish(self.root, "root", 1)
            fixture_helpers.write_fixture_report(
                self.root, "root", count=10, covered=9, percent=90.0
            )
            with self.assertRaises(coverage_result.CoverageResultError):
                local_result.local_finish(self.root, "root", 0)
        receipt_path = self.root / coverage_result.REPORT_DIRECTORY / "root-local-result.json"
        self.assertTrue(receipt_path.exists())
        self.assertEqual(json.loads(receipt_path.read_bytes())["role"], "collection")

    def test_collection_receipt_accepts_partial_and_strict_wrapper_rejects(self) -> None:
        fixture_helpers.write_fixture_report(self.root, "root", count=10, covered=9, percent=90.0)
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            collection = local_result.local_collect_finish(self.root, "root", 0)
            self.assertTrue(collection["created"])
            self.assertTrue(local_result.local_collection_validate(self.root, "root")["valid"])
            with self.assertRaisesRegex(coverage_result.CoverageResultError, "100/0"):
                local_result.local_validate(self.root, "root")
            anchor_directory = local_anchor._anchor_directory(self.root, create=False)
            self.assertIsNotNone(anchor_directory)
            anchor = local_anchor._read(cast(Path, anchor_directory), "root")
            if anchor is None:
                self.fail("collection anchor is missing")
            self.assertEqual(anchor["state"], "valid")
        receipt = json.loads(
            (self.root / coverage_result.REPORT_DIRECTORY / "root-local-result.json").read_bytes()
        )
        self.assertEqual(receipt["role"], "collection")

    def test_different_validation_identity_preserves_existing_collection_anchor(self) -> None:
        self.prepare_reports()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
            patch.object(coverage_local_policy, "_execution_environment_digest", return_value="a" * 64) as environment,
        ):
            for validate in (local_result.local_collection_validate, local_result.local_validate):
                with self.subTest(validate=validate.__name__):
                    environment.return_value = "a" * 64
                    self.begin_producer("root")
                    directory = local_anchor._anchor_directory(self.root, create=False)
                    self.assertIsNotNone(directory)
                    pending_path = cast(Path, directory) / "root.json"
                    initial = json.loads(pending_path.read_bytes())
                    self.assertTrue(local_anchor.begin_root_collection(
                        self.root, initial["identitySha256"], initial["epoch"]))
                    pending_bytes = pending_path.read_bytes()
                    pending = json.loads(pending_bytes)
                    self.assertEqual(pending["state"], "pending")
                    self.assertEqual(local_anchor.read_epoch(
                        self.root, "root", pending["identitySha256"]), pending["epoch"])
                    self.assertEqual(pending_path.read_bytes(), pending_bytes)
                    local_result.local_collect_finish(self.root, "root", 0)
                    anchor_path = cast(Path, directory) / "root.json"
                    original_anchor = anchor_path.read_bytes()
                    self.assertTrue(local_result.local_collection_validate(self.root, "root")["valid"])
                    environment.return_value = "b" * 64
                    with self.assertRaises(local_result.LocalCoverageError):
                        validate(self.root, "root")
                    self.assertEqual(anchor_path.read_bytes(), original_anchor)
                    environment.return_value = "a" * 64
                    self.assertTrue(local_result.local_collection_validate(self.root, "root")["valid"])

    def test_collection_validation_rejects_malformed_report(self) -> None:
        self.prepare_reports()
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context),
        ):
            self.begin_producer("root")
            local_result.local_collect_finish(self.root, "root", 0)
            (self.root / coverage_result.REPORT_DIRECTORY / "root.json").write_text("{bad\n")
            with self.assertRaises(coverage_result.CoverageResultError):
                local_result.local_collection_validate(self.root, "root")
            anchor_directory = local_anchor._anchor_directory(self.root, create=False)
            self.assertIsNotNone(anchor_directory)
            anchor = local_anchor._read(cast(Path, anchor_directory), "root")
            if anchor is None:
                self.fail("collection anchor is missing")
            self.assertEqual(anchor["state"], "pending")

    def test_strict_policy_uses_rows_authenticated_before_report_mutation(self) -> None:
        fixture_helpers.write_fixture_report(self.root, "root", count=10, covered=9, percent=90.0)
        with (
            patch.object(coverage_local_sources, "_source_state", return_value=self.source_state),
            patch.object(coverage_local_policy, "_local_context", return_value=self.context) as context_mock,
        ):
            self.begin_producer("root")
            local_result.local_collect_finish(self.root, "root", 0)
            context_before_validate = context_mock.call_count
            original = local_result._collection_report_records

            def rows_then_mutate(repo: Path, producer: str) -> list[dict[str, object]]:
                rows = original(repo, producer)
                fixture_helpers.write_fixture_report(repo, "root", count=10, covered=10)
                return rows

            with (
                patch.object(coverage_local_policy, "_collection_report_records", side_effect=rows_then_mutate) as rows_mock,
                patch.object(coverage_local_identity, "_bound_identity", wraps=local_result._bound_identity) as identity_mock,
            ):
                with self.assertRaises(coverage_result.CoveragePolicyError):
                    local_result.local_validate(self.root, "root")
            self.assertEqual(identity_mock.call_count, 1)
            self.assertEqual(rows_mock.call_count, 1)
            self.assertEqual(context_mock.call_count, context_before_validate + 1)

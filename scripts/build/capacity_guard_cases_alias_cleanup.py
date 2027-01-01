from __future__ import annotations
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
from cargo_capacity_guard import (
    JsonObject,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
import capacity_guard_cases_metadata_leaf_fixture


class AliasCleanupCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_source_drift_after_last_artifact_stage_rejects_purge(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact = self.artifact_fixture(directory)
            marker = target.parent / "source.marker"
            marker.write_text("stable\n")

            def verify_source() -> None:
                if marker.read_text() != "stable\n":
                    raise RuntimeError("source inputs changed after artifact staging")

            original_rename = os.rename
            staged_artifacts = 0

            def rename_and_drift(
                source: str | os.PathLike[str], destination: str | os.PathLike[str], *,
                src_dir_fd: int | None = None, dst_dir_fd: int | None = None,
            ) -> None:
                nonlocal staged_artifacts
                original_rename(source, destination, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
                if str(destination).startswith(".capacity-artifact-"):
                    staged_artifacts += 1
                    marker.write_text("changed after last artifact staging\n")

            current = self.measured_size(target)
            with patch('os.rename', side_effect=rename_and_drift), \
                    ProfileLocks(target, verify_source) as epoch:
                code, report = evict_artifacts(
                    target, current - 1, current, False, [target / "debug/app"], epoch,
                )
            self.assertEqual(code, 1, report)
            self.assertIn("source inputs changed after artifact staging", report.get("error", ""))
            self.assertEqual(staged_artifacts, 1)
            self.assertEqual(report["deleted_files"], 0)
            self.assertTrue(report["staged_paths"])

    def test_profile_lock_verify_calls_input_once_and_propagates_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory).resolve() / "target"
            target.mkdir()
            calls: list[str] = []
            def check() -> None:
                calls.append("check")
            with ProfileLocks(target, check) as epoch:
                epoch.verify()
            self.assertEqual(calls, ["check"])
            def fail() -> None:
                calls.append("failure")
                raise RuntimeError("bound input failed")
            with ProfileLocks(target, fail) as epoch, self.assertRaisesRegex(RuntimeError, "bound input failed"):
                epoch.verify()
            self.assertEqual(calls, ["check", "failure"])

    @unittest.skipIf(os.name == "nt", "POSIX library alias callback fixture")
    def test_bound_library_alias_cleanup_runs_one_complete_check_per_roots_and_preserves_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            complete_calls: list[int] = []
            root_check_pending = False
            root_callback_calls: list[int] = []
            def verify() -> None:
                nonlocal root_check_pending
                complete_calls.append(len(complete_calls) + 1)
                if root_check_pending:
                    root_check_pending = False
                    root_callback_calls.append(len(root_callback_calls) + 1)
            target, profile, proof, protected, selected = self.library_alias_fixture(directory, verify)
            identity_calls: list[int] = []
            original = ProfileLocks._verify_identities
            def track_identity(epoch: ProfileLocks) -> None:
                nonlocal root_check_pending
                identity_calls.append(len(identity_calls) + 1)
                original(epoch)
                root_check_pending = True
            before = self.file_tree_bytes(target)
            with patch.object(ProfileLocks, "_verify_identities", track_identity):
                code, report = self.library_alias_evict(target, profile, proof, protected)
            self.assertEqual(code, 0, report)
            self.assertGreater(len(identity_calls), 0)
            self.assertEqual(len(identity_calls), len(root_callback_calls) * 2)
            self.assertGreater(len(complete_calls), len(root_callback_calls))
            self.assertEqual(report["deleted_files"], 4)
            for path in selected:
                self.assertFalse(path.exists())
            self.assertTrue((profile / "incremental/fixture-abc").is_dir())
            self.assertTrue((profile / "incremental/fixture-abc" / next(
                child.name for child in (profile / "incremental/fixture-abc").iterdir() if child.is_dir()
            ) / "work-products.bin").exists())
            self.assertTrue((profile / ".fingerprint/fixture-1111111111111111/lib-fixture").exists())
            for path in protected:
                self.assertEqual(path.read_bytes(), before[path.relative_to(target).as_posix()])

    @unittest.skipIf(os.name == "nt", "POSIX library alias partial cleanup fixture")
    def test_verified_alias_units_allow_partial_cleanup_but_do_not_admit_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, proof, protected, selected = self.library_alias_fixture(directory, lambda: None)
            (profile / "app").write_bytes(b"protected output" * 65536)
            before = self.measured_size(target)
            protected_bytes = {path: path.read_bytes() for path in protected}
            fingerprint_bytes = sum(path.stat().st_blocks * 512 for path in (profile / ".fingerprint").rglob("*")
                                    if path.is_file())
            code, finite = self.library_alias_evict(
                target, profile, proof, protected, required_extra_bytes=fingerprint_bytes + 512,
            )
            self.assertEqual(code, 0, finite)
            self.assertGreater(finite["estimated_candidate_bytes"], 0)
            self.assertEqual(before - self.measured_size(target), finite["estimated_candidate_bytes"])
            self.assertTrue(all(not path.exists() for path in selected))
            self.assertTrue(all(path.read_bytes() == content for path, content in protected_bytes.items()))
            maximum = before - finite["estimated_candidate_bytes"] - fingerprint_bytes - 512
            report: JsonObject = {
                "metric_available": True,
                "current_bytes": before, "threshold_bytes": self.measured_size(target) + 1,
                "active_sweep_maxsize_bytes": maximum, "cleanup_attempts": [],
                "finite_cleanup": finite,
            }
            guard.record_cleanup_result(report, target, 0, json.dumps(finite), False)
            self.assertEqual(report["cleanup_status"], "incomplete")
            self.assertFalse(report["cleanup_goal_reached"])
            self.assertFalse(report["remaining_over_capacity"])
            self.assertTrue(guard._safe_incomplete_cleanup_below_hardcap(report))

            result, workers, _goal, still_protected, alias_modes, _retained_paths = self._run_incomplete_admission_mode("library-alias")
            self.assertEqual((result, workers), (1, 0))
            self.assertEqual(still_protected, b"protected")
            self.assertEqual(alias_modes, (False, False))

    @unittest.skipIf(os.name == "nt", "POSIX library alias ownership fixture")
    def test_empty_verified_alias_selection_still_rejects_insufficient_goal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, proof, protected, selected = self.library_alias_fixture(directory, lambda: None)
            code, report = self.library_alias_evict(target, profile, proof, [*protected, selected[0]], dry_run=True)
            self.assertEqual(code, 1, report)
            self.assertIn("insufficient closed inactive artifact capacity", report["error"])
            self.assertEqual(report["estimated_candidate_bytes"], 0)
            self.assertTrue(all(path.exists() for path in selected))

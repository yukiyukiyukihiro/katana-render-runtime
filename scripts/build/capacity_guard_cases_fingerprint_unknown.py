from __future__ import annotations
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard_lock import (
    ProfileLocks,
    _metadata_at,
    evict_artifacts,
)
import capacity_guard_cases_metadata_leaf_fixture


class FingerprintUnknownCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_closed_hardlink_set_is_evicted_once_in_allocated_metric(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, _, artifact = self.artifact_fixture(directory)
            alias = artifact.with_name("libalias-3333333333333333.rlib")
            os.link(artifact, alias)
            allocated = artifact.stat().st_blocks * 512
            code, report = self.evict_fixture(target)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["estimated_candidate_bytes"], allocated)
            self.assertEqual(report["deleted_files"], 2)
            self.assertFalse(alias.exists())

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_fingerprint_protected_or_unknown_alias_blocks_all_artifact_operations(self) -> None:
        for explicit in (False, True):
            with self.subTest(explicit=explicit), tempfile.TemporaryDirectory() as directory:
                target, _, fp, artifact = self.artifact_fixture(directory)
                hash_file = fp / "lib-fixture"
                if explicit:
                    protected = [hash_file]
                else:
                    os.link(hash_file, Path(directory) / "hash-alias")
                    protected = []
                code, report = self.evict_fixture(target, protected)
                self.assertEqual(code, 1)
                self.assertTrue(fp.exists())
                self.assertEqual(artifact.read_bytes(), b"x" * 8192)
                self.assertEqual(report["staged_paths"], [])

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_dry_run_and_unknown_artifact_names_leave_originals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact = self.artifact_fixture(directory)
            unknown = profile / "deps/unknown.bin"
            unknown.write_bytes(b"retain")
            code, report = self.evict_fixture(target, dry_run=True)
            self.assertEqual(code, 0)
            self.assertTrue(artifact.exists())
            self.assertTrue(fp.exists())
            self.assertEqual(report["staged_paths"], [])
            code, report = self.evict_fixture(target)
            self.assertEqual(code, 0, report)
            self.assertEqual(unknown.read_bytes(), b"retain")

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_auxiliary_eviction_also_invalidates_all_fingerprints(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact = self.artifact_fixture(directory)
            auxiliary = artifact.with_suffix(".d")
            artifact.rename(auxiliary)
            code, report = self.evict_fixture(target)
            self.assertEqual(code, 0, report)
            self.assertFalse(auxiliary.exists())
            self.assertFalse(fp.exists())

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_dry_run_uses_metadata_without_opening_regular_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact = self.artifact_fixture(directory)
            with patch('cargo_capacity_guard_lock_paths._regular', side_effect=AssertionError("regular FD opened")):
                code, report = self.evict_fixture(target, dry_run=True)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["candidate_paths"], [str(artifact.relative_to(target))])
            self.assertTrue(fp.exists())
            self.assertTrue(artifact.exists())
            self.assertEqual(report["staged_paths"], [])

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_actual_metadata_revalidates_selected_without_rechecking_unselected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _, artifact = self.artifact_fixture(directory)
            unselected = artifact.with_name("libnewer-3333333333333333.rlib")
            unselected.write_bytes(b"newer" * 2048)
            os.utime(artifact, ns=(1, 1))
            opened = []
            def observe(descriptor: int, name: str, device: int) -> os.stat_result:
                opened.append(name)
                return _metadata_at(descriptor, name, device)
            current = self.measured_size(target)
            needed = artifact.stat().st_blocks * 512
            with ProfileLocks(target) as epoch, patch('cargo_capacity_guard_lock_paths._metadata_at', side_effect=observe), patch('cargo_capacity_guard_lock_paths._regular', side_effect=AssertionError("payload FD opened")):
                code, report = evict_artifacts(target, current - needed, current, False,
                                               [profile / "app"], epoch)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["candidate_paths"], [str(artifact.relative_to(target))])
            self.assertIn(artifact.name, opened)
            self.assertEqual(opened.count(unselected.name), 1)
            self.assertTrue(unselected.exists())

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_selected_symlink_mutation_is_rejected_before_fingerprint_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact = self.artifact_fixture(directory)
            referent = Path(directory).resolve() / "referent"
            referent.write_bytes(b"retain-referent")
            backup = Path(directory).resolve() / "saved-artifact"
            calls = 0
            def mutate(descriptor: int, name: str, device: int) -> os.stat_result:
                nonlocal calls
                if name == artifact.name:
                    calls += 1
                if name == artifact.name and calls == 3 and not backup.exists():
                    artifact.rename(backup)
                    artifact.symlink_to(referent)
                return _metadata_at(descriptor, name, device)
            with patch('cargo_capacity_guard_lock_paths._metadata_at', side_effect=mutate):
                code, report = self.evict_fixture(target)
            self.assertEqual(code, 1, report)
            self.assertTrue(artifact.is_symlink())
            self.assertTrue(fp.exists())
            self.assertEqual(referent.read_bytes(), b"retain-referent")
            self.assertEqual(report["staged_paths"], [])
            self.assertEqual(report["deleted_files"], 0)

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_interruption_before_invalidation_preserves_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact = self.artifact_fixture(directory)
            with patch('os.rename', side_effect=OSError("owned interruption")):
                code, report = self.evict_fixture(target)
            self.assertEqual(code, 1)
            self.assertTrue(fp.exists())
            self.assertTrue(artifact.exists())
            self.assertEqual(report["deleted_files"], 0)

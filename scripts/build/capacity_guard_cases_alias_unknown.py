from __future__ import annotations
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from typing import Literal
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
import capacity_guard_cases_metadata_leaf_fixture


class AliasUnknownCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX library alias callback fixture")
    def test_bound_library_alias_final_checks_fail_before_unlink(self) -> None:
        for mutation in ("callback", "native-lock", "session-drift"):
            with self.subTest(mutation=mutation):
                self._assert_bound_library_alias_final_check_fails(mutation)

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_generic_cleanup_keeps_callback_per_root_and_rejects_wrapped_alias_checker(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _fp, _artifact, _cache, _object = self.incremental_fixture(directory)
            calls: list[int] = []
            def verify() -> None:
                calls.append(len(calls) + 1)
            identity_calls: list[int] = []
            original = ProfileLocks._verify_identities
            def track_identity(epoch: ProfileLocks) -> None:
                identity_calls.append(len(identity_calls) + 1)
                original(epoch)
            current = self.measured_size(target)
            with patch.object(ProfileLocks, "_verify_identities", track_identity):
                with ProfileLocks(target, verify) as epoch:
                    code, report = evict_artifacts(
                        target, current - 1, current, True, [profile / "app"], epoch,
                        incremental_prefixes=["fixture-"],
                    )
            self.assertEqual(code, 0, report)
            self.assertGreater(len(identity_calls), 0)
            self.assertEqual(len(calls), len(identity_calls))
            self.assertEqual(report["deleted_files"], 0)

        with tempfile.TemporaryDirectory() as directory:
            def check() -> None:
                return None
            target, profile, proof, protected, selected = self.library_alias_fixture(directory, check)
            def wrapped() -> None:
                check()
            with ProfileLocks(target, wrapped) as epoch:
                code, report = self.library_alias_evict(target, profile, proof, protected, epoch=epoch)
            self.assertEqual(code, 1, report)
            self.assertIn("library alias cleanup requires bound classifiers", report["error"])
            self.assertEqual(report["deleted_files"], 0)
            self.assertTrue(all(path.exists() for path in selected))

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_unknown_alias_and_explicit_protected_inode_are_retained(self) -> None:
        for explicit in (False, True):
            with self.subTest(explicit=explicit), tempfile.TemporaryDirectory() as directory:
                target, _, fp, artifact = self.artifact_fixture(directory)
                outside = Path(directory) / "consumer"
                os.link(artifact, outside)
                inode = artifact.stat().st_ino
                code, report = self.evict_fixture(target, [outside] if explicit else [])
                self.assertEqual(code, 0, report)
                self.assertEqual(artifact.stat().st_ino, inode)
                self.assertEqual(outside.read_bytes(), b"x" * 8192)
                self.assertTrue(fp.exists())
                reason: Literal["retained_protected_inodes", "retained_unknown_alias_inodes"] = (
                    "retained_protected_inodes" if explicit else "retained_unknown_alias_inodes"
                )
                self.assertEqual(report[reason], 1)
                diagnostics = report["retained_unknown_alias_diagnostics"]
                if explicit:
                    self.assertEqual(diagnostics, [])
                else:
                    self.assertEqual(len(diagnostics), 1)
                    self.assertEqual(diagnostics[0]["st_nlink"], 2)
                    self.assertEqual(diagnostics[0]["candidate_row_count"], 1)
                    self.assertEqual(diagnostics[0]["unique_path_count"], 1)
                    self.assertEqual(diagnostics[0]["paths"], [str(artifact.relative_to(target))])

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_unknown_alias_diagnostic_distinguishes_duplicate_candidate_path_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact = self.artifact_fixture(directory)
            native_listdir = os.listdir
            deps_identity = (artifact.parent.stat().st_dev, artifact.parent.stat().st_ino)

            def duplicate_deps_listing(path: str | bytes | os.PathLike[str] | int) -> list[str] | list[bytes]:
                names = native_listdir(path)
                if isinstance(path, int):
                    value = os.fstat(path)
                    if (value.st_dev, value.st_ino) == deps_identity:
                        return [*names, *([artifact.name] * 5)]
                return names

            with patch('os.listdir', side_effect=duplicate_deps_listing):
                code, report = self.evict_fixture(target)

            self.assertEqual(code, 0, report)
            self.assertEqual(report["retained_unknown_alias_inodes"], 1)
            diagnostic = report["retained_unknown_alias_diagnostics"][0]
            self.assertEqual(diagnostic["st_nlink"], 1)
            self.assertEqual(diagnostic["candidate_row_count"], 6)
            self.assertEqual(diagnostic["unique_path_count"], 1)
            self.assertEqual(diagnostic["paths"], [str(artifact.relative_to(target))] * 5)
            self.assertLessEqual(len(diagnostic["paths"]), 5)
            self.assertTrue(artifact.exists())
            self.assertTrue(fp.exists())
            self.assertEqual(report["deleted_files"], 0)

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_unknown_alias_diagnostic_is_limited_to_first_five_inode_groups(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, first = self.artifact_fixture(directory)
            artifacts = [first]
            first_alias = Path(directory) / "consumer-first"
            os.link(first, first_alias)
            outside_aliases = [first_alias]
            for index in range(6):
                artifact = profile / "deps" / f"libextra-{index:016x}.rlib"
                artifact.write_bytes(b"extra")
                outside = Path(directory) / f"consumer-{index}"
                os.link(artifact, outside)
                artifacts.append(artifact)
                outside_aliases.append(outside)

            code, report = self.evict_fixture(target)

            self.assertEqual(code, 0, report)
            self.assertEqual(report["retained_unknown_alias_inodes"], 7)
            diagnostics = report["retained_unknown_alias_diagnostics"]
            self.assertEqual(len(diagnostics), 5)
            self.assertTrue(all(len(item["paths"]) <= 5 for item in diagnostics))
            self.assertTrue(all(item["candidate_row_count"] == 1 for item in diagnostics))
            self.assertTrue(all(item["unique_path_count"] == 1 for item in diagnostics))
            self.assertTrue(all(artifact.exists() for artifact in artifacts))
            self.assertTrue(all(alias.exists() for alias in outside_aliases))
            self.assertTrue(fp.exists())
            self.assertEqual(report["deleted_files"], 0)

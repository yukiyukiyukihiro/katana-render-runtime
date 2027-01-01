from __future__ import annotations
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard_lock import (
    _metadata_at,
)
import capacity_guard_cases_metadata_leaf_fixture


class LeafSourceCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_source_leaf_exchange_at_rename_retains_replacement_and_referent(self) -> None:
        for symlink in (False, True):
            with self.subTest(symlink=symlink), tempfile.TemporaryDirectory() as directory:
                target, _, fp, artifact = self.artifact_fixture(directory)
                referent = Path(directory).resolve() / "referent"
                referent.write_bytes(b"retain-referent")
                backup = Path(directory).resolve() / "original-artifact"
                replacement = Path(directory).resolve() / "replacement"
                replacement.write_bytes(b"replacement")
                original = os.rename
                def exchange(
                    source: str,
                    destination: str,
                    *,
                    src_dir_fd: int | None = None,
                    dst_dir_fd: int | None = None,
                    artifact_name: str = artifact.name,
                    rename: Callable[..., None] = original,
                    backup_path: Path = backup,
                    is_symlink: bool = symlink,
                    referent_path: Path = referent,
                    replacement_path: Path = replacement,
                ) -> None:
                    if source == artifact_name:
                        rename(source, str(backup_path), src_dir_fd=src_dir_fd)
                        if is_symlink:
                            os.symlink(referent_path, source, dir_fd=src_dir_fd)
                        else:
                            rename(str(replacement_path), source, dst_dir_fd=src_dir_fd)
                    rename(source, destination, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
                with patch('os.rename', side_effect=exchange):
                    code, report = self.evict_fixture(target)
                self.assertEqual(code, 1, report)
                self.assertEqual(report["deleted_files"], 0)
                self.assertTrue(report["recovery_required_paths"])
                self.assertFalse(fp.exists())
                self.assertEqual(backup.read_bytes(), b"x" * 8192)
                self.assertEqual(referent.read_bytes(), b"retain-referent")

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_stage_leaf_or_alias_change_refuses_unlink_and_preserves_dirty_state(self) -> None:
        for alias in (False, True):
            with self.subTest(alias=alias), tempfile.TemporaryDirectory() as directory:
                target, _, fp, _ = self.artifact_fixture(directory)
                outside = Path(directory).resolve() / "outside"
                replacement = Path(directory).resolve() / "replacement"
                replacement.write_bytes(b"replacement")
                calls = 0
                def change(
                    descriptor: int,
                    name: str,
                    device: int,
                    *,
                    is_alias: bool = alias,
                    outside_path: Path = outside,
                    replacement_path: Path = replacement,
                ) -> os.stat_result:
                    nonlocal calls
                    if name.startswith(".capacity-artifact-"):
                        calls += 1
                        if calls == 2:
                            if is_alias:
                                os.link(name, outside_path, src_dir_fd=descriptor)
                            else:
                                os.rename(name, str(outside_path), src_dir_fd=descriptor)
                                os.rename(str(replacement_path), name, dst_dir_fd=descriptor)
                    return _metadata_at(descriptor, name, device)
                with patch('cargo_capacity_guard_lock_paths._metadata_at', side_effect=change):
                    code, report = self.evict_fixture(target)
                self.assertEqual(code, 1, report)
                self.assertEqual(report["deleted_files"], 0)
                self.assertTrue(report["recovery_required_paths"])
                self.assertFalse(fp.exists())
                self.assertTrue(outside.exists())

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_leaf_metadata_checks_do_not_scale_with_other_fingerprint_directories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _, artifact = self.artifact_fixture(directory)
            for index in range(100):
                fp = profile / ".fingerprint" / f"extra-{index}"
                fp.mkdir()
                (fp / "hash").write_bytes(b"old")
            for index in range(3):
                artifact.with_name(f"libother-{index:016x}.rlib").write_bytes(b"x" * 8192)
            original_stat, original_fstat = os.stat, os.fstat
            original_rename, original_unlink = os.rename, os.unlink
            calls = 0
            events: dict[str, list[int]] = {"move": [], "purge": []}
            def count_stat(
                path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
                *, dir_fd: int | None = None, follow_symlinks: bool = True,
            ) -> os.stat_result:
                nonlocal calls
                calls += 1
                return original_stat(path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
            def count_fstat(descriptor: int) -> os.stat_result:
                nonlocal calls
                calls += 1
                return original_fstat(descriptor)
            def move(
                source: str | bytes | os.PathLike[str] | os.PathLike[bytes],
                destination: str | bytes | os.PathLike[str] | os.PathLike[bytes],
                *, src_dir_fd: int | None = None, dst_dir_fd: int | None = None,
            ) -> None:
                if str(destination).startswith(".capacity-artifact-"):
                    events["move"].append(calls)
                original_rename(source, destination, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
            def purge(name: str, *, dir_fd: int | None = None) -> None:
                if str(name).startswith(".capacity-artifact-"):
                    events["purge"].append(calls)
                original_unlink(name, dir_fd=dir_fd)
            with patch('os.stat', side_effect=count_stat), \
                    patch('os.fstat', side_effect=count_fstat), \
                    patch('os.rename', side_effect=move), \
                    patch('os.unlink', side_effect=purge):
                code, report = self.evict_fixture(target)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["deleted_files"], 4)
            for phase, observations in events.items():
                self.assertEqual(len(observations), 4, phase)
                self.assertLess(max(observations[index + 1] - left for index, left in enumerate(observations[:-1])), 100, phase)

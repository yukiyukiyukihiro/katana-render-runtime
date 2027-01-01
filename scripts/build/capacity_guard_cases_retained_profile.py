from __future__ import annotations
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard_lock import (
    _acquire_incremental_session_lock,
)
import capacity_guard_cases_metadata_leaf_fixture


class RetainedProfileCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_thresholds_and_unknown_members_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, old, _latest, working = self.retained_incremental_fixture(directory)
            eligible = [*old.iterdir(), working / "dep-graph.part.bin"]
            capacity = sum(path.stat().st_blocks * 512 for path in eligible)
            code, report = self.retained_incremental_evict(target, capacity + 1, capacity + 1, dry_run=True)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["candidate_paths"], [])
            code, report = self.retained_incremental_evict(target, capacity + 2, 1, dry_run=True)
            self.assertEqual(code, 1, report)
            self.assertIn("insufficient", report["error"])
            self.assertTrue(old.exists())
            self.assertTrue(working.exists())

        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, old, _latest, working = self.retained_incremental_fixture(directory)
            unknown = old / "unknown.bin"
            unknown.write_bytes(b"unknown")
            available = sum(path.stat().st_blocks * 512 for path in [*old.iterdir(), working / "dep-graph.part.bin"])
            code, report = self.retained_incremental_evict(target, available + 1, 1, dry_run=True)
            self.assertEqual(code, 1, report)
            self.assertTrue(old.exists())
            self.assertTrue(unknown.exists())
            self.assertTrue(working.exists())

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_protected_alias_blocks_whole_session(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _fp, _artifact, old, _latest, _working = self.retained_incremental_fixture(directory)
            index = old / "dep-graph.bin"
            alias = profile / "deps/libfixture-alias-4444444444444444.rlib"
            os.link(index, alias)
            available = sum(path.stat().st_blocks * 512 for path in [*old.iterdir(), alias])
            code, report = self.retained_incremental_evict(target, available + 1, 1, dry_run=True)
            self.assertEqual(code, 1, report)
            self.assertFalse(any(str(old.relative_to(target)) in path for path in report["candidate_paths"]))
            self.assertTrue(index.exists())
            self.assertTrue(alias.exists())

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_protected_session_lock_retains_whole_session(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, artifact, old, _latest, _working = self.retained_incremental_fixture(directory)
            lock_path = old.parent / ("-".join(old.name.split("-")[:3]) + ".lock")
            old_files = sorted(old.iterdir())
            old_bytes = sum(path.stat().st_blocks * 512 for path in old_files)
            code, report = self.retained_incremental_evict(
                target, old_bytes + 1, 1, protected_refs=[artifact, lock_path],
            )
            self.assertEqual(code, 1, report)
            self.assertIn("insufficient", report["error"])
            self.assertFalse(any(str(old.relative_to(target)) in path for path in report["candidate_paths"]))
            self.assertTrue(all(path.exists() for path in old_files))
            self.assertTrue(lock_path.exists())

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_ambiguous_lock_prefix_waits_for_real_shared_reader(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, old, _latest, _working = self.retained_incremental_fixture(directory)
            duplicate = old.with_name(old.name[:-25] + "b" * 25)
            duplicate.mkdir()
            (duplicate / "unknown.bin").write_bytes(b"preserve unknown session")
            lock_path = old.parent / ("-".join(old.name.split("-")[:3]) + ".lock")
            old_files = sorted(old.iterdir())
            old_bytes = sum(path.stat().st_blocks * 512 for path in old_files)
            real_acquire = _acquire_incremental_session_lock
            real_rmdir = os.rmdir
            attempted_sessions: list[str] = []
            children: list[subprocess.Popen[str]] = []
            reader_state: list[str] = []

            def acquire(
                owner: Path, owner_fd: int, session_name: str, device: int,
                protected: set[tuple[int, int]],
            ) -> tuple[int, Path, tuple[int, int, int]] | None:
                attempted_sessions.append(session_name)
                result = real_acquire(owner, owner_fd, session_name, device, protected)
                if result is not None and not children:
                    code = (
                        "import fcntl,sys; h=open(sys.argv[1],'r+'); print('waiting',flush=True); "
                        "fcntl.lockf(h.fileno(),fcntl.LOCK_SH); print('acquired',flush=True); sys.stdin.read()"
                    )
                    child = subprocess.Popen(
                        [sys.executable, "-c", code, str(lock_path)], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    )
                    children.append(child)
                    if child.stdout is None or child.stdout.readline().strip() != "waiting":
                        raise AssertionError("shared reader did not start")
                return result

            def rmdir(name: str, *, dir_fd: int | None = None) -> None:
                if name == old.name and children:
                    child_stdout = children[0].stdout
                    if child_stdout is None:
                        raise AssertionError("shared reader stdout missing")
                    reader_state.append(child_stdout.readline().strip())
                    if reader_state[-1] != "acquired":
                        raise AssertionError("shared reader did not acquire before old session removal")
                real_rmdir(name, dir_fd=dir_fd)

            try:
                with patch('cargo_capacity_guard_lock_incremental._acquire_incremental_session_lock', side_effect=acquire), \
                        patch('os.rmdir', side_effect=rmdir):
                    code, report = self.retained_incremental_evict(target, old_bytes + 1, 1)
                self.assertEqual(code, 1, report)
                self.assertIn("insufficient", report["error"])
                self.assertNotIn(old.name, attempted_sessions)
                self.assertFalse(any(str(old.relative_to(target)) in path for path in report["candidate_paths"]))
                self.assertTrue(all(path.exists() for path in old_files))
                self.assertTrue((duplicate / "unknown.bin").exists())
                if children and children[0].stdout is not None:
                    reader_state.append(children[0].stdout.readline().strip())
                self.assertIn("acquired", reader_state)
            finally:
                for child in children:
                    if child.stdin is not None:
                        child.stdin.close()
                    child.communicate(timeout=5)

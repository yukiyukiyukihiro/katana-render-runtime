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
    _metadata_at,
)
from capacity_guard_cases_support import incremental_session_lock_holder
import capacity_guard_cases_metadata_leaf_fixture


class ProfileRetainedCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_malformed_sibling_entry_blocks_shared_lock_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, old, _latest, _working = self.retained_incremental_fixture(directory)
            lock_prefix = "-".join(old.name.split("-")[:3])
            malformed = old.parent / f"{lock_prefix}-unknown"
            malformed.write_bytes(b"unknown owner entry sharing lock prefix")
            lock_attempts: list[str] = []
            real_acquire = _acquire_incremental_session_lock

            def acquire(
                owner: Path, owner_fd: int, session_name: str, device: int,
                protected: set[tuple[int, int]],
            ) -> tuple[int, Path, tuple[int, int, int]] | None:
                lock_attempts.append(session_name)
                return real_acquire(owner, owner_fd, session_name, device, protected)

            old_bytes = sum(path.stat().st_blocks * 512 for path in old.iterdir())
            with patch('cargo_capacity_guard_lock_incremental._acquire_incremental_session_lock', side_effect=acquire):
                code, report = self.retained_incremental_evict(target, old_bytes + 1, 1, dry_run=True)
            self.assertEqual(code, 1, report)
            self.assertIn("insufficient", report["error"])
            self.assertNotIn(old.name, lock_attempts)
            self.assertFalse(any(str(old.relative_to(target)) in path for path in report["candidate_paths"]))
            self.assertTrue(old.exists())
            self.assertTrue(malformed.exists())

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_lock_replacement_before_purge_fails_without_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, old, _latest, _working = self.retained_incremental_fixture(directory)
            lock_path = old.parent / ("-".join(old.name.split("-")[:3]) + ".lock")
            detached_lock = lock_path.with_suffix(".detached")
            real_metadata = _metadata_at
            product_calls = 0
            children: list[subprocess.Popen[str]] = []
            reader_state: list[str] = []

            def metadata(descriptor: int, name: str, device: int) -> os.stat_result:
                nonlocal product_calls
                if name == "product.o":
                    product_calls += 1
                if not children and name == "product.o" and product_calls == 2:
                    lock_path.rename(detached_lock)
                    lock_path.write_bytes(b"replacement lock inode")
                    code = (
                        "import fcntl,sys; h=open(sys.argv[1],'r+'); "
                        "fcntl.lockf(h.fileno(),fcntl.LOCK_SH|fcntl.LOCK_NB); "
                        "print('acquired',flush=True); sys.stdin.read()"
                    )
                    child = subprocess.Popen(
                        [sys.executable, "-c", code, str(lock_path)], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    )
                    children.append(child)
                    if child.stdout is None:
                        raise AssertionError("shared reader stdout missing")
                    reader_state.append(child.stdout.readline().strip())
                return real_metadata(descriptor, name, device)

            try:
                with patch('cargo_capacity_guard_lock_paths._metadata_at', side_effect=metadata):
                    old_bytes = sum(path.stat().st_blocks * 512 for path in old.iterdir())
                    code, report = self.retained_incremental_evict(target, old_bytes + 1, 1)
                self.assertEqual(code, 1, report)
                self.assertIn("incremental session lock changed", report["error"])
                self.assertTrue(old.exists())
                self.assertTrue(all(path.is_file() for path in old.iterdir()))
                self.assertTrue(lock_path.exists())
                self.assertTrue(detached_lock.exists())
                self.assertEqual(reader_state, ["acquired"])
            finally:
                for child in children:
                    if child.stdin is not None:
                        child.stdin.close()
                    child.communicate(timeout=5)

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_shared_reader_lock_blocks_finalized_session(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, old, _latest, _working = self.retained_incremental_fixture(directory)
            match = old.name.split("-")
            lock_path = old.parent / f"s-{match[1]}-{match[2]}.lock"
            with incremental_session_lock_holder(lock_path, "shared") as child_stdout:
                self.assertEqual(child_stdout.readline().strip(), "ready")
                old_bytes = sum(path.stat().st_blocks * 512 for path in old.iterdir())
                code, report = self.retained_incremental_evict(target, old_bytes + 1, 1, dry_run=True)
                self.assertEqual(code, 1, report)
                self.assertFalse(any(str(old.relative_to(target)) in path for path in report["candidate_paths"]))
                self.assertTrue(old.exists())

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_active_working_lock_blocks_removal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _profile, _fp, _artifact, _old, _latest, working = self.retained_incremental_fixture(directory)
            match = working.name.split("-")
            lock_path = working.parent / f"s-{match[1]}-{match[2]}.lock"
            with incremental_session_lock_holder(lock_path, "exclusive") as child_stdout:
                self.assertEqual(child_stdout.readline().strip(), "ready")
                working_file = working / "dep-graph.part.bin"
                old_capacity = sum(path.stat().st_blocks * 512 for path in _old.iterdir())
                working_capacity = working_file.stat().st_blocks * 512
                code, report = self.retained_incremental_evict(
                    target, old_capacity + working_capacity + 1, 1, dry_run=True,
                )
                self.assertEqual(code, 1, report)
                self.assertNotIn(str(working_file.relative_to(target)), report["candidate_paths"])
                self.assertTrue(working.exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_finite_suffix_scope_and_profile_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact, cache, obj = self.incremental_fixture(directory)
            retained = [cache.with_suffix('.txt'), cache.parent / 'session.lock',
                        profile / 'build/owned/out/product.o',
                        profile / 'gn_out/product.o',
                        profile / 'incremental/other-abc/session/product.o']
            for path in retained:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'retain')
            code, preview = self.incremental_evict(target, dry_run=True)
            self.assertEqual(code, 0, preview)
            self.assertEqual(set(preview['candidate_paths']),
                             {str(p.relative_to(target)) for p in [artifact, obj, *cache.parent.glob('*.bin')]})
            self.assertTrue(fp.exists())
            code, report = self.incremental_evict(target)
            self.assertEqual(code, 0, report)
            self.assertEqual(report['deleted_files'], 5)
            self.assertFalse(fp.exists())
            self.assertTrue(all(not p.exists() for p in [artifact, cache, obj]))
            self.assertTrue(all(p.read_bytes() == b'retain' for p in retained))

from __future__ import annotations
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
from capacity_guard_cases_support import windows_lock_fixture
import capacity_guard_cases_metadata_leaf_fixture


class ProfileLocksCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_profile_locks_acquire_failure_closes_unregistered_handle(self) -> None:
        for failure in (None, RuntimeError("native runtime failure"), KeyboardInterrupt(), OSError("native denied")):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                target = Path(directory).resolve()
                epoch = ProfileLocks(target)
                events: list[tuple[int, int, int]] = []
                with windows_lock_fixture(events, failure) as (module, handles, descriptors), \
                        patch.object(module, "LK_NBLCK", "invalid" if failure is None else 2):
                    expected = (RuntimeError if failure is None else
                                BlockingIOError if isinstance(failure, OSError) else type(failure))
                    with self.assertRaises(expected) as rejected:
                        with epoch:
                            self.fail("failed profile acquisition admitted guard work")
                    if isinstance(failure, OSError):
                        self.assertIs(rejected.exception.__cause__, failure)
                    elif failure is not None:
                        self.assertIs(rejected.exception, failure)
                    self.assertEqual(len(handles), 1)
                    self.assertTrue(handles[0].closed)
                    self.assertEqual(epoch.handles, [])
                    self.assertEqual(epoch.identities, [])
                    self.assertEqual(epoch.ancestors, [])
                    with self.assertRaises(OSError):
                        os.fstat(descriptors[0])

    def test_profile_locks_creates_empty_target_after_clean(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = (Path(directory) / "target").resolve()
            self.assertFalse(target.exists())
            with ProfileLocks(target):
                self.assertTrue(target.is_dir())
                self.assertTrue((target / ".cargo-lock").is_file())
            self.assertTrue(target.is_dir())

    @unittest.skipIf(os.name == "nt", "POSIX custom coverage profile eviction fixture")
    def test_known_coverage_profile_is_retained_and_evicted_by_existing_ownership(self) -> None:
        from cargo_capacity_guard_lock import _profiles, retained_profile_paths

        with tempfile.TemporaryDirectory() as directory:
            target = (Path(directory) / "target").resolve()
            profile = target / "llvm-cov-performance-baseline" / "krr-coverage"
            (profile / "deps").mkdir(parents=True)
            (profile / ".fingerprint/fixture-1111111111111111").mkdir(parents=True)
            (profile / ".fingerprint/fixture-1111111111111111/lib-fixture").write_bytes(b"old-hash")
            artifact = profile / "deps/libfixture-2222222222222222.rlib"
            artifact.write_bytes(b"x" * 8192)
            protected = profile / "app"
            protected.write_bytes(b"current-app")

            self.assertEqual(_profiles(target), [profile])
            self.assertEqual(retained_profile_paths(target, [profile]), (profile,))
            fingerprint = profile / ".fingerprint/fixture-1111111111111111/lib-fixture"
            with ProfileLocks(target) as epoch:
                current_bytes = self.measured_size(target)
                code, report = evict_artifacts(
                    target, 1, current_bytes, False, [], epoch,
                    retained_profiles=[profile], auxiliary_only_profiles=[profile],
                )
            self.assertEqual(code, 1, report)
            self.assertIn("active profiles retained", report.get("error", ""))
            self.assertEqual(artifact.read_bytes(), b"x" * 8192)
            self.assertEqual(fingerprint.read_bytes(), b"old-hash")
            self.assertTrue(profile.is_dir())
            with ProfileLocks(target) as epoch:
                current_bytes = self.measured_size(target)
                code, report = evict_artifacts(
                    target, 1, current_bytes, False, [protected], epoch,
                )
            self.assertEqual(code, 0, report)
            self.assertFalse(artifact.exists())
            self.assertTrue(protected.exists())
            self.assertIn("llvm-cov-performance-baseline/krr-coverage", report["invalidated_profiles"])

    def test_unknown_nested_profile_name_remains_rejected(self) -> None:
        from cargo_capacity_guard_lock import retained_profile_paths

        with tempfile.TemporaryDirectory() as directory:
            target = (Path(directory) / "target").resolve()
            profile = target / "llvm-cov-performance-baseline" / "custom-profile"
            profile.mkdir(parents=True)
            with self.assertRaisesRegex(RuntimeError, "known profile scope"):
                retained_profile_paths(target, [profile])

    @unittest.skipIf(os.name == "nt", "POSIX symlink rejection fixture")
    def test_profile_locks_does_not_create_target_through_symlink_ancestor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            outside = root / "outside"
            outside.mkdir()
            link = root / "linked-target"
            link.symlink_to(outside, target_is_directory=True)
            target = link / "target"
            with self.assertRaises(OSError):
                with ProfileLocks(target):
                    pass
            self.assertFalse((outside / "target").exists())

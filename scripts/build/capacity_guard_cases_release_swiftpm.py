from __future__ import annotations
import os
import stat
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
from cargo_capacity_guard import (
    resolve_target,
    size_bytes,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
from capacity_guard_cases_support import windows_lock_fixture
import capacity_guard_cases_metadata_leaf_fixture


class ReleaseSwiftpmCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_profile_locks_release_failure_closes_all_fds_and_state(self) -> None:
        def release_case(invalid_api: bool) -> None:
            with tempfile.TemporaryDirectory() as directory:
                target = Path(directory).resolve()
                for profile in ("debug", "release"):
                    (target / profile / "deps").mkdir(parents=True)
                epoch = ProfileLocks(target)
                events: list[tuple[int, int, int]] = []
                with windows_lock_fixture(events) as (module, handles, descriptors):
                    epoch.__enter__()
                    ancestor_fds = [descriptor for _, descriptor, _ in epoch.ancestors]
                    native_close = os.close
                    closed_ancestors: list[int] = []
                    released_handles: list[int] = []

                    def unlock(descriptor: int, operation: int, count: int) -> None:
                        released_handles.append(descriptor)
                        self.assertEqual((operation, count), (3, 1))
                        if len(released_handles) == 1:
                            raise RuntimeError("first unlock failed")

                    def close(descriptor: int) -> None:
                        closed_ancestors.append(descriptor)
                        native_close(descriptor)

                    message = "file-lock API is unavailable" if invalid_api else "first unlock failed"
                    with patch.object(module, "LK_UNLCK", "invalid" if invalid_api else 3), \
                            patch.object(module, "locking", unlock), patch.object(os, "close", close), \
                            self.assertRaisesRegex(RuntimeError, message) as rejected:
                        epoch.__exit__(None, None, None)
                    self.assertEqual(released_handles, [] if invalid_api else list(reversed(descriptors)))
                    self.assertEqual(closed_ancestors, list(reversed(ancestor_fds)))
                    self.assertTrue(all(handle.closed for handle in handles))
                    self.assertEqual(epoch.handles, [])
                    self.assertEqual(epoch.identities, [])
                    self.assertEqual(epoch.ancestors, [])
                    for descriptor in [*descriptors, *ancestor_fds]:
                        with self.assertRaises(OSError):
                            os.fstat(descriptor)
                    if invalid_api:
                        error: BaseException | None = rejected.exception
                        chain = []
                        while error is not None:
                            chain.append(error)
                            error = error.__context__
                        self.assertEqual(len(chain), len(handles))

        for invalid_api in (False, True):
            with self.subTest(invalid_api=invalid_api):
                release_case(invalid_api)

    @unittest.skipIf(os.name == "nt", "allocated block metric unavailable on Windows")
    def test_swiftpm_release_aliases_are_counted_without_following_them(self) -> None:
        cases = ((package, coverage) for package in ("apple-cf", "coretext-rs")
                 for coverage in (None, *sorted(guard.SWIFTPM_COVERAGE_TARGETS)))
        for package, coverage in cases:
            with self.subTest(package=package, coverage=coverage), tempfile.TemporaryDirectory() as directory:
                target = Path(directory) / "target"
                target.mkdir()
                alias, product = self.swiftpm_alias_fixture(target, package, coverage_subtarget=coverage)
                self.assertEqual(resolve_target(Path(directory), str(target)), target.resolve())
                expected_inodes: set[tuple[int, int]] = set()
                expected = 0
                for path in target.rglob("*"):
                    value = path.lstat()
                    if stat.S_ISREG(value.st_mode) or path == alias:
                        identity = (value.st_dev, value.st_ino)
                        if identity not in expected_inodes:
                            expected_inodes.add(identity)
                            expected += value.st_blocks * 512
                self.assertTrue(product.is_dir())
                self.assertEqual(self.measured_size(target), expected)

    @unittest.skipIf(os.name == "nt", "POSIX symlink rejection fixture")
    def test_swiftpm_release_alias_rejects_unpinned_shapes_and_producers(self) -> None:
        cases: tuple[tuple[str, str, bool, bool, str | None], ...] = (
            ("apple-cf", "/tmp/release", False, False, None),
            ("apple-cf", "../../../../../../outside", False, False, None),
            ("apple-cf", "missing/Release", False, False, None),
            ("apple-cf", "out/Products/Release", True, False, None),
            ("unknown-crate", "out/Products/Release", False, False, None),
            ("apple-cf", "out/Products/Release", False, True, None),
            ("apple-cf", "out/Products/Release", False, False, "llvm-cov-unknown"),
        )
        for package, link_text, wrong_kind, wrong_output, coverage in cases:
            with self.subTest(package=package, link_text=link_text, wrong_kind=wrong_kind,
                              wrong_output=wrong_output, coverage=coverage), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                target = root / "target"
                target.mkdir()
                if link_text == "../../../../../../outside":
                    outside = root / "outside"
                    outside.mkdir()
                    alias_parent = target / "debug" / "build" / f"{package}-0123456789abcdef" / "out" / "swift-build"
                    self.assertNotIn(outside.resolve(), target.resolve().parents)
                    with self.assertRaises(ValueError):
                        (alias_parent / link_text).resolve().relative_to(target.resolve())
                alias, _product = self.swiftpm_alias_fixture(
                    target, package, link_text, wrong_kind, wrong_output, coverage,
                )
                self.assertIsNone(guard._swiftpm_release_alias_stat(alias, target))
                with self.assertRaisesRegex(RuntimeError, "refusing symlink"):
                    resolve_target(root, str(target))
                self.assertIsNotNone(size_bytes(target))

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_missing_protection_input_blocks_eviction(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact = self.artifact_fixture(directory)
            with ProfileLocks(target) as epoch:
                code, report = evict_artifacts(target, 1, self.measured_size(target), False, [], epoch)
            self.assertEqual(code, 1)
            self.assertIn("protected consumer references", report["error"])
            self.assertTrue(fp.exists())
            self.assertTrue(artifact.exists())

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_eviction_invalidates_fingerprint_without_hash_pairing_and_keeps_uplift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact = self.artifact_fixture(directory)
            code, report = self.evict_fixture(target)
            self.assertEqual(code, 0, report)
            self.assertFalse(fp.exists())
            self.assertFalse(artifact.exists())
            self.assertEqual((profile / "app").read_bytes(), b"current-app")
            self.assertEqual(report["deleted_files"], 1)
            self.assertEqual(report["candidate_paths"], report["staged_paths"])

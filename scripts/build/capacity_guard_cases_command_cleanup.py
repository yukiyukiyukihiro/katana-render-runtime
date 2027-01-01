from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard import (
    record_cleanup_result,
    run as run_guard,
)
from cargo_capacity_guard_lock import (
    busy_processes,
)
import capacity_guard_cases_metadata_leaf_fixture


class CommandCleanupCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_interruption_after_invalidation_does_not_restore_old_hash(self) -> None:
        for after_purge in (False, True):
            with self.subTest(after_purge=after_purge), tempfile.TemporaryDirectory() as directory:
                target, profile, fp, artifact = self.artifact_fixture(directory)
                other = artifact.with_name("libother-4444444444444444.rlib")
                other.write_bytes(b"y" * 8192)
                original = os.unlink if after_purge else os.rename
                calls = 0
                def interrupted(
                    path: str,
                    *args: str,
                    rename_operation: Callable[..., None] = original,
                    **kwargs: int | None,
                ) -> None:
                    nonlocal calls
                    calls += 1
                    if calls == 2:
                        raise OSError("owned interruption")
                    rename_operation(path, *args, **kwargs)
                with patch("os.unlink" if after_purge else "os.rename", interrupted):
                    code, report = self.evict_fixture(target)
                self.assertEqual(code, 1)
                self.assertFalse(fp.exists())
                self.assertTrue(list(profile.glob(".capacity-invalidated-*")))
                self.assertEqual(report["deleted_files"], 1 if after_purge else 0)
                before = self.measured_size(target)
                code, recovery = self.evict_fixture(target)
                self.assertEqual(code, 1)
                self.assertTrue(recovery["recovery_required_paths"])
                self.assertEqual(recovery["deleted_files"], 0)
                self.assertEqual(self.measured_size(target), before)
                self.assertFalse(fp.exists())

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_interrupted_profile_is_visible_with_explicit_recovery_information(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact = self.artifact_fixture(directory)
            original = os.rename
            def interrupted(
                path: str,
                destination: str,
                *,
                rename_operation: Callable[..., None] = original,
                src_dir_fd: int | None = None,
                dst_dir_fd: int | None = None,
            ) -> None:
                if path == artifact.name:
                    raise OSError("owned interruption after invalidation")
                rename_operation(path, destination, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
            with patch('os.rename', interrupted):
                code, report = self.evict_fixture(target)
            self.assertEqual(code, 1)
            self.assertFalse(fp.parent.exists())
            before = artifact.stat().st_ino
            code, recovery = self.evict_fixture(target)
            self.assertEqual(code, 1)
            self.assertEqual(recovery["recovery_required_profile"], "debug")
            self.assertTrue(recovery["recovery_required_paths"])
            self.assertEqual(artifact.stat().st_ino, before)
            self.assertEqual(recovery["staged_paths"], [])

    @unittest.skipIf(os.name == "nt", "POSIX native no-follow eviction fixture")
    def test_post_capacity_failure_blocks_command_without_retry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _, _ = self.artifact_fixture(directory)
            root = Path(directory)
            state = root / "state.json"
            state.write_text(json.dumps({"baseline_bytes": 1, "metric": "unique-inode-allocated-bytes",
                                        "metric_version": 1, "target": str(target)}))
            marker = root / "command-ran"
            args = argparse.Namespace(target=str(target), target_dir=None, state=str(state), factor=2.0,
                                      dry_run=False, print_json=True, protected_ref=[profile / "app"],
                                      command=[sys.executable, "-c", f"open({str(marker)!r},'w').close()"])
            output = io.StringIO()
            with patch('capacity_values._root', return_value=root), \
                 patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                 contextlib.redirect_stdout(output):
                result = run_guard(args)
            report = json.loads(output.getvalue())
            self.assertEqual(result, 1)
            self.assertEqual(report["cleanup_status"], "incomplete")
            self.assertEqual(report["threshold_bytes"], 2)
            self.assertEqual(len(report["cleanup_attempts"]), 1)
            self.assertFalse(marker.exists())
            self.assertTrue((profile / "app").exists())

    def test_cleanup_error_precedes_dry_run_metric_and_goal_statuses(self) -> None:
        for dry_run, post_clean, maximum in (
            (True, 10, 1),
            (False, 10, 1),
            (False, None, 1),
        ):
            with self.subTest(dry_run=dry_run, post_clean=post_clean, maximum=maximum), \
                    tempfile.TemporaryDirectory() as directory:
                target = Path(directory) / "target"
                target.mkdir()
                report: dict[str, object] = {
                    "current_bytes": 10,
                    "threshold_bytes": 5,
                    "active_sweep_maxsize_bytes": maximum,
                    "finite_cleanup": {"error": "preserved eviction failure"},
                }
                with patch('capacity_swiftpm.size_bytes', return_value=post_clean):
                    record_cleanup_result(report, target, 1, "raw eviction failure", dry_run)
                self.assertEqual(report["cleanup_status"], "failed")
                self.assertFalse(report["cleanup_goal_reached"])
                self.assertTrue(report["remaining_over_capacity"])
                self.assertEqual(report["finite_cleanup"], {"error": "preserved eviction failure"})

    def test_windows_inspection_unavailable_skips_native_cleanup_and_command(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            target.mkdir()
            (target / "artifact").write_bytes(b"x" * 8192)
            state = root / "state.json"
            state.write_text(json.dumps({"baseline_bytes": 1, "metric": "unique-inode-allocated-bytes",
                                        "metric_version": 1, "target": str(target)}))
            with patch('os.name', "nt"):
                busy = busy_processes(target, root)
            self.assertEqual(busy, ["process inspection unavailable on Windows"])
            args = argparse.Namespace(target=str(target), target_dir=None, state=str(state), factor=2.0,
                                      dry_run=False, print_json=True, command=["never-run"])
            output = io.StringIO()
            with patch('capacity_values._root', return_value=root), \
                 patch('cargo_capacity_guard_lock.busy_processes', return_value=busy), \
                 patch('capacity_swiftpm.size_bytes', return_value=8192), \
                 patch('cargo_capacity_guard_lock.ProfileLocks') as locks, \
                 patch('subprocess.run') as command, \
                 contextlib.redirect_stdout(output):
                result = run_guard(args)
            self.assertEqual(result, 1)
            self.assertEqual(json.loads(output.getvalue())["clean_skipped"], "busy")
            locks.assert_not_called()
            command.assert_not_called()

from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import inspect as inspect_capacity
from cargo_capacity_guard import (
    run as run_guard,
)
import capacity_guard_cases_metadata_leaf_fixture


class CapacityRequireCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_require_capacity_rejects_busy_over_capacity_without_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            protected = root / "protected.bin"
            protected.write_bytes(b"protected")
            root, target, _state, args = self.require_capacity_fixture(
                directory, over_capacity=True, protected=(protected,),
            )
            output = io.StringIO()
            with patch('capacity_values._root', return_value=root), \
                 patch('cargo_capacity_guard_lock.busy_processes', return_value=["busy"]), \
                 contextlib.redirect_stdout(output):
                result = run_guard(args)
            self.assertEqual(result, 1)
            self.assertEqual(json.loads(output.getvalue())["clean_skipped"], "busy")

    def test_require_capacity_rejects_child_command(self) -> None:
        args = argparse.Namespace(
            target="/tmp/target", target_dir=None, state="/tmp/state", factor=2.0,
            dry_run=False, print_json=False, protected_ref=[], require_capacity=True,
            command=["cargo", "build"],
        )
        with self.assertRaisesRegex(RuntimeError, "no-child admission"):
            run_guard(args)

    def test_require_capacity_rejects_unavailable_metric(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, _target, _state, args = self.require_capacity_fixture(directory)
            with patch('capacity_values._root', return_value=root), \
                 patch('capacity_swiftpm.size_bytes', return_value=None):
                self.assertEqual(run_guard(args), 1)

    def test_require_capacity_rejects_state_change_during_admission(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, _target, _state, args = self.require_capacity_fixture(directory)
            with patch('capacity_values._root', return_value=root), \
                 patch('capacity_baseline.state_identity', side_effect=[(1, 1, "a"), (1, 2, "b")]), \
                 patch('capacity_baseline.inspect', return_value={
                     "metric_available": True, "baseline_bytes": 1, "current_bytes": 8192,
                     "threshold_bytes": 2, "over_capacity": True,
                 }), \
                 patch('cargo_capacity_guard_lock.evict_artifacts') as evict:
                with self.assertRaisesRegex(RuntimeError, "changed before eviction"):
                    run_guard(args)
                evict.assert_not_called()

    def test_require_capacity_rejects_cargo_lock_busy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, _target, _state, args = self.require_capacity_fixture(
                directory, over_capacity=True,
            )
            with patch('capacity_values._root', return_value=root), \
                 patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                 patch('cargo_capacity_guard_lock.ProfileLocks', side_effect=BlockingIOError("busy")):
                self.assertEqual(run_guard(args), 1)

    def test_require_capacity_rejects_failed_eviction(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, _target, _state, args = self.require_capacity_fixture(
                directory, over_capacity=True,
            )
            class Epoch:
                input_check = None
                def verify(self) -> None:
                    return None
            class Locks:
                def __enter__(self) -> Epoch:
                    return Epoch()
                def __exit__(self, *exc: object) -> None:
                    return None
            with patch('capacity_values._root', return_value=root), \
                 patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                 patch('cargo_capacity_guard_lock.ProfileLocks', return_value=Locks()), \
                 patch('cargo_capacity_guard_lock.evict_artifacts', return_value=(1, {})):
                self.assertEqual(run_guard(args), 1)

    @unittest.skipIf(os.name == "nt", "allocated block metric unavailable on Windows")
    def test_size_counts_unique_inode_allocated_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target"
            target.mkdir()
            original = target / "original"
            original.write_bytes(b"x" * 4096)
            duplicate = target / "duplicate"
            os.link(original, duplicate)
            sparse = target / "sparse"
            with sparse.open("wb") as handle:
                handle.truncate(1024 * 1024)
            expected = sum(
                stat.st_blocks * 512
                for stat in (original.stat(), sparse.stat())
            )
            self.assertEqual(self.measured_size(target), expected)
            self.assertLess(self.measured_size(target), original.stat().st_size + duplicate.stat().st_size + sparse.stat().st_size)

    def test_legacy_logical_size_state_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            state.write_text(json.dumps({"baseline_bytes": 1, "target": str(target)}))
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"),
                 "--root", str(root), "--target", str(target), "--state", str(state)],
                cwd=root, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("metric is missing or obsolete", result.stderr)

    def test_unavailable_metric_skips_capacity_and_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            with patch('capacity_swiftpm.size_bytes', return_value=None):
                report = inspect_capacity(root, target, state, 2.0)
            self.assertIs(report["metric_available"], False)
            self.assertIsNone(report["current_bytes"])
            self.assertFalse(report["over_capacity"])
            self.assertIsNone(report["baseline_bytes"])

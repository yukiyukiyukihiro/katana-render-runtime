from __future__ import annotations
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    run as run_guard,
)
import capacity_guard_cases_metadata_leaf_fixture


class CapacityUncalibratedCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_missing_baseline_reports_uncalibrated_without_cleaning(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            artifact = target / "existing"
            artifact.write_bytes(b"existing build")
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"),
                 "--root", str(root), "--target", str(target), "--print-json"],
                cwd=root, capture_output=True, text=True, check=True,
            )
            report = json.loads(result.stdout)
            self.assertEqual(report["cleanup_status"], "uncalibrated")
            self.assertIsNone(report["baseline_bytes"])
            self.assertEqual(artifact.read_bytes(), b"existing build")

    def test_require_capacity_preserves_empty_bootstrap_but_rejects_nonempty_uncalibrated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            protected = root / "protected.bin"
            protected.write_bytes(b"protected")
            state = root / "tmp/.cargo-capacity-guard-v2.json"
            environment = dict(os.environ, CARGO_CAPACITY_PROTECTED_REFS=json.dumps([str(protected)]))
            empty = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"),
                 "--root", str(root), "--target", str(target), "--state", str(state),
                 "--require-capacity", "--print-json"],
                cwd=root, env=environment, capture_output=True, text=True, check=False,
            )
            self.assertEqual(empty.returncode, 0, empty.stderr)
            self.assertEqual(json.loads(empty.stdout)["cleanup_status"], "uncalibrated")
            artifact = target / "existing"
            artifact.write_bytes(b"existing build")
            nonempty = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"),
                 "--root", str(root), "--target", str(target), "--state", str(state),
                 "--require-capacity", "--print-json"],
                cwd=root, env=environment, capture_output=True, text=True, check=False,
            )
            self.assertEqual(nonempty.returncode, 1)
            self.assertEqual(json.loads(nonempty.stdout)["cleanup_status"], "uncalibrated")
            self.assertEqual(artifact.read_bytes(), b"existing build")

    def test_capacity_admission_threshold_still_controls_cleanup_trigger(self) -> None:
        for current in (199, 200):
            with self.subTest(current=current), tempfile.TemporaryDirectory() as directory:
                root, target, state, args = self.require_capacity_fixture(directory)
                state.write_text(json.dumps({
                    "baseline_bytes": 100,
                    "metric": "unique-inode-allocated-bytes",
                    "metric_version": 1,
                    "target": str(target),
                }))
                state_before = state.read_bytes()
                output = io.StringIO()
                with patch('capacity_values._root', return_value=root), \
                     patch('capacity_swiftpm.size_bytes', return_value=current), \
                     patch('cargo_capacity_guard_lock.evict_artifacts') as evict, \
                     contextlib.redirect_stdout(output):
                    result = run_guard(args)
                report = json.loads(output.getvalue())
                self.assertEqual(result, 0, report)
                self.assertEqual(report["threshold_bytes"], 200)
                self.assertFalse(report["over_capacity"])
                self.assertEqual(report["cleanup_status"], "not-needed")
                self.assertEqual(state.read_bytes(), state_before)
                evict.assert_not_called()

    def test_fixed_capacity_boundary_keeps_threshold_and_low_water_goal(self) -> None:
        baseline = 7_680 * 1024**2
        threshold = 15 * 1024**3
        for current, expected_goal, expected_status in (
            (threshold, None, "not-needed"),
            (threshold + 1, baseline, "completed"),
        ):
            with self.subTest(current=current), tempfile.TemporaryDirectory() as directory:
                root, target, state, args = self.require_capacity_fixture(directory)
                protected = root / "protected.bin"
                protected.write_bytes(b"protected")
                args.protected_ref = [str(protected)]
                state.write_text(json.dumps({
                    "baseline_bytes": baseline,
                    "metric": "unique-inode-allocated-bytes",
                    "metric_version": 1,
                    "target": str(target),
                }))
                output = io.StringIO()
                sizes = [current] if expected_goal is None else [current, baseline]
                with patch('capacity_values._root', return_value=root), \
                     patch('capacity_swiftpm.size_bytes', side_effect=sizes), \
                     patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                     patch('cargo_capacity_guard_lock.evict_artifacts', return_value=(0, {})) as evict, \
                     contextlib.redirect_stdout(output):
                    result = run_guard(args)
                report = json.loads(output.getvalue())
                self.assertEqual(result, 0, report)
                self.assertEqual(report["threshold_bytes"], threshold)
                self.assertEqual(report["cleanup_status"], expected_status)
                self.assertEqual(report.get("cleanup_goal_bytes"), expected_goal)
                self.assertFalse(report["remaining_over_capacity"])
                if expected_goal is None:
                    evict.assert_not_called()
                else:
                    self.assertEqual(evict.call_args.args[1], baseline)
                self.assertEqual(protected.read_bytes(), b"protected")

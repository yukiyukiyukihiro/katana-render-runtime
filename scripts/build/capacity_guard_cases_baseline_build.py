from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from cargo_capacity_guard import inspect as inspect_capacity
from cargo_capacity_guard import (
    resolve_target,
)
from cargo_capacity_guard_lock import (
    is_successful_build,
)
import capacity_guard_cases_metadata_leaf_fixture


class BaselineBuildCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX allocated block metric contract")
    def test_measured_inspect_serializes_explicit_metric_availability_for_empty_and_nonempty_targets(self) -> None:
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        target = root / "target"
        target.mkdir()
        state = root / "state.json"
        empty = json.loads(json.dumps(inspect_capacity(root, target, state, 2.0)))
        self.assertIs(empty["metric_available"], True)
        self.assertEqual(empty["current_bytes"], 0)
        self.assertIsNone(empty["threshold_bytes"])
        payload = target / "payload"
        payload.write_bytes(b"measured capacity" * 256)
        measured = payload.stat().st_blocks * 512
        state.write_text(json.dumps({"target": str(target), "metric": "unique-inode-allocated-bytes",
                                    "metric_version": 1, "baseline_bytes": measured * 2}))
        report = json.loads(json.dumps(inspect_capacity(root, target, state, 2.0)))
        self.assertIs(report["metric_available"], True)
        self.assertEqual(report["current_bytes"], measured)
        self.assertEqual(report["threshold_bytes"], measured * 4)
        self.assertIs(report["over_capacity"], False)
        self.assertNotIn("cleanup_status", report)

    def test_metadata_uses_project_configuration_from_another_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "Cargo.toml").write_text("[package]\nname='configured-fixture'\nversion='0.1.0'\nedition='2021'\n")
            (root / "src").mkdir()
            (root / "src/main.rs").write_text("fn main() {}\n")
            (root / ".cargo").mkdir()
            (root / ".cargo/config.toml").write_text('[build]\ntarget-dir="build-output"\n')
            self.assertEqual(resolve_target(root), root / "build-output")

    def test_rejects_escape_and_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = Path(directory).parent / f"{root.name}-outside"
            outside.mkdir()
            self.assertRaises(RuntimeError, resolve_target, root, str(outside))
            target = root / "target"
            target.symlink_to(outside)
            self.assertRaises(RuntimeError, resolve_target, root, "target")

    def test_size_and_dry_run_do_not_clean(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target/debug/incremental"
            target.mkdir(parents=True)
            (target / "old").write_bytes(b"x" * 20)
            state = root / "state.json"
            state.write_text(json.dumps({"baseline_bytes": 1, "metric": "unique-inode-allocated-bytes", "metric_version": 1, "target": str(root / "target")}))
            command = ["python3", str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(root / "target"), "--state", str(state), "--dry-run", "--print-json", "--protected-ref", str(target / "old")]
            result = subprocess.run(command, cwd=Path(__file__).parent, text=True, capture_output=True, check=True)
            self.assertTrue((target / "old").exists())
            report = json.loads(result.stdout)
            self.assertTrue(report["over_capacity"])
            self.assertIn(report["cleanup_status"], {"dry-run", "failed"})
            self.assertEqual(report["post_clean_bytes"], report["current_bytes"])
            self.assertEqual(report["actual_removed_bytes"], 0)
            self.assertTrue(report["remaining_over_capacity"])

    def test_success_sets_baseline_only_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            (root / "Cargo.toml").write_text("[package]\nname='guard-fixture'\nversion='0.1.0'\nedition='2021'\n")
            (root / "src").mkdir()
            (root / "src/main.rs").write_text("fn main() {}\n")
            state = root / "state.json"
            command = ["python3", str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(target), "--state", str(state), "--", "cargo", "build"]
            subprocess.run(command, cwd=root, check=True)
            baseline = json.loads(state.read_text())["baseline_bytes"]
            subprocess.run(command, cwd=root, check=True)
            self.assertEqual(json.loads(state.read_text())["baseline_bytes"], baseline)

    def test_successful_build_on_dirty_target_does_not_record_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            (target / "preexisting-artifact").write_bytes(b"old")
            (root / "Cargo.toml").write_text("[package]\nname='dirty-guard-fixture'\nversion='0.1.0'\nedition='2021'\n")
            (root / "src").mkdir()
            (root / "src/main.rs").write_text("fn main() {}\n")
            state = root / "state.json"
            command = [sys.executable, str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(target), "--state", str(state), "--print-json", "--", "cargo", "build"]
            result = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
            report = json.loads(result.stdout)
            self.assertFalse(report["baseline_eligible"])
            self.assertFalse(state.exists())

    def test_failed_build_does_not_create_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            command = ["python3", str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(target), "--state", str(state), "--", "python3", "-c", "raise SystemExit(7)"]
            result = subprocess.run(command, cwd=root, check=False)
            self.assertEqual(result.returncode, 7)
            self.assertFalse(state.exists())

    def test_normal_wrapper_report_is_stderr_json(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            command = ["python3", str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(target), "--", "python3", "-c", "pass"]
            result = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
            self.assertEqual(result.stdout, "")
            report = json.loads(result.stderr)
            self.assertIn("over_capacity", report)

    def test_non_cargo_command_named_build_does_not_create_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            command = ["python3", str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(target), "--state", str(state), "--", "python3", "-c", "open('target/output','wb').write(b'abc')", "build"]
            subprocess.run(command, cwd=root, check=True)
            self.assertFalse(state.exists())

    def test_build_command_shape_is_strict(self) -> None:
        self.assertTrue(is_successful_build(["cargo", "+stable", "build"]))
        self.assertTrue(is_successful_build(["rtk", "proxy", "cargo", "build"]))
        self.assertTrue(is_successful_build(["rtk", "cargo", "+stable", "build"]))
        self.assertFalse(is_successful_build(["python3", "build"]))
        self.assertFalse(is_successful_build(["cargo", "check"]))
        self.assertFalse(is_successful_build(["cargo", "build", "--help"]))

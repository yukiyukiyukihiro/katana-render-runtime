from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from cargo_capacity_guard import (
    resolve_target,
)
from cargo_capacity_guard_lock import (
    busy_processes,
)
import capacity_guard_cases_metadata_leaf_fixture


class TargetAreCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "fcntl lock fixture is POSIX-only")
    def test_held_real_profile_lock_skips_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            lock_path = target / "debug/.cargo-lock"
            lock_path.parent.mkdir(parents=True)
            (target / "debug/artifact").write_bytes(b"x" * 4)
            state = root / "state.json"
            state.write_text(json.dumps({"baseline_bytes": 1, "metric": "unique-inode-allocated-bytes", "metric_version": 1, "target": str(target)}))
            holder_code = "import fcntl,os,time; h=open(os.environ['GUARD_LOCK_PATH'],'a+'); fcntl.flock(h.fileno(), fcntl.LOCK_EX); print('ready',flush=True); time.sleep(10)"
            holder_env = os.environ.copy()
            holder_env["GUARD_LOCK_PATH"] = str(lock_path)
            holder = subprocess.Popen([sys.executable, "-c", holder_code], env=holder_env, stdout=subprocess.PIPE, text=True)
            try:
                holder_stdout = holder.stdout
                if holder_stdout is None:
                    raise AssertionError("lock holder stdout pipe was not created")
                self.assertEqual(holder_stdout.readline().strip(), "ready")
                command = ["python3", str(Path(__file__).resolve().parent / "cargo_capacity_guard.py"), "--root", str(root), "--target", str(target), "--state", str(state), "--dry-run", "--print-json"]
                result = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
                report = json.loads(result.stdout)
                self.assertIn(report["clean_skipped"], {"busy", "cargo-lock-busy"})
                if report["clean_skipped"] == "cargo-lock-busy":
                    self.assertIn(".cargo-lock", report["busy_lock"])
            finally:
                if holder_stdout is not None:
                    holder_stdout.close()
                holder.terminate()
                holder.wait(timeout=5)

    def test_invalid_factor_and_state_target_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            script = str(Path(__file__).resolve().parent / "cargo_capacity_guard.py")
            for factor in ("nan", "inf", "0", "-2"):
                result = subprocess.run(["python3", script, "--root", str(root), "--target", str(target), "--factor", factor], cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, factor)
            state = root / "state.json"
            state.write_text(json.dumps({"baseline_bytes": 1, "metric": "unique-inode-allocated-bytes", "metric_version": 1, "target": str(root / "other-target")}))
            result = subprocess.run(["python3", script, "--root", str(root), "--target", str(target), "--state", str(state)], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            state.write_text(json.dumps({"baseline_bytes": 1, "metric": "unique-inode-allocated-bytes", "metric_version": 1}))
            result = subprocess.run(["python3", script, "--root", str(root), "--target", str(target), "--state", str(state)], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires its recorded target", result.stderr)

    def test_target_dir_conflict_and_child_symlink_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            (target / "linked").symlink_to(root)
            with self.assertRaises(RuntimeError):
                resolve_target(root, str(target))
            script = str(Path(__file__).resolve().parent / "cargo_capacity_guard.py")
            result = subprocess.run(["python3", script, "--root", str(root), "--target", str(target), "--target-dir", str(target)], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)

    def test_root_and_metadata_mismatch_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Cargo.toml").write_text("[package]\nname='metadata-fixture'\nversion='0.1.0'\nedition='2021'\n")
            (root / "src").mkdir()
            (root / "src/main.rs").write_text("fn main() {}\n")
            self.assertRaises(RuntimeError, resolve_target, root, str(root))
            self.assertRaises(RuntimeError, resolve_target, root, str(root / "other-target"))

    def test_process_inspection_failure_is_busy(self) -> None:
        class Result:
            returncode = 1
            stdout = ""

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch('subprocess.run', return_value=Result()):
                busy = busy_processes(root / "target", root)
            self.assertTrue(busy)

    def test_lsof_failure_ignores_only_process_confirmed_gone(self) -> None:
        class LsofResult:
            returncode = 1
            stdout = ""

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
            child.terminate()
            child.wait(timeout=5)
            ps_result = SimpleNamespace(
                returncode=0,
                stdout=f"{child.pid} 1 cargo build --workspace\n",
            )
            with patch('os.getpid', return_value=999999), \
                    patch('subprocess.run', side_effect=[ps_result, LsofResult()]):
                busy = busy_processes(root / "target", root)
            self.assertEqual(busy, [])

    def test_lsof_failure_stays_busy_for_alive_or_unverifiable_process(self) -> None:
        class LsofResult:
            returncode = 1
            stdout = ""

        for failure in (PermissionError("permission denied"), OSError("unknown process state")):
            with self.subTest(failure=type(failure).__name__), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                ps_result = SimpleNamespace(returncode=0, stdout="424242 1 cargo build --workspace\n")
                with patch('os.getpid', return_value=999999), \
                        patch('subprocess.run', side_effect=[ps_result, LsofResult()]), \
                        patch('os.kill', side_effect=failure):
                    busy = busy_processes(root / "target", root)
                self.assertEqual(busy, ["pid 424242: lsof failed"])

    def test_target_binary_is_busy_even_without_cargo_name(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            class Result:
                returncode = 0
                stdout = f"123 1 /tmp/katana_render_runtime_test {target}/debug/app --token guard-test-secret\n"
            with patch('os.getpid', return_value=999), patch(
                'subprocess.run', return_value=Result()
            ):
                busy = busy_processes(target, root)
            self.assertEqual(len(busy), 1)
            self.assertIn("123", busy[0])
            self.assertNotIn("guard-test-secret", busy[0])
            self.assertNotIn("--token", busy[0])

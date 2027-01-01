from __future__ import annotations
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch
from update_performance_harness_lock_cases_support import MODULE
import update_performance_harness_lock_cases_update_html_performance_harness_lock_fixture


class RunUpdateCases(update_performance_harness_lock_cases_update_html_performance_harness_lock_fixture.UpdateHtmlPerformanceHarnessLockFixture):
    def test_run_update_does_not_sync_pin_when_retention_validation_fails(self) -> None:
        root, gate = self.keep_fixture()
        before = gate.read_text(encoding="utf-8")
        parent = self.retained_parent()
        root_lock = root / "Cargo.lock"
        harness_lock = root / MODULE.HARNESS_MANIFEST.with_name("Cargo.lock")

        def drift(argv: list[str], *, cwd: Path, check: bool) -> subprocess.CompletedProcess[bytes]:
            self.assertEqual(cwd, root)
            self.assertTrue(check)
            if "sdk-only@1.0.0" in argv:
                root_lock.write_bytes(parent.replace(b'"1.0.0"', b'"1.0.1"'))
                harness_lock.write_bytes(parent.replace(b'"1.5.3"', b'"1.5.5"'))
            return subprocess.CompletedProcess(argv, 0)

        with patch.object(MODULE, "load_pinned_parent_lock", return_value=parent):
            with self.assertRaisesRegex(ValueError, "retain immutable crc32fast"):
                MODULE.run_update(["rtk", "cargo"], root, drift)
        self.assertEqual(root_lock.read_bytes(), parent)
        self.assertEqual(harness_lock.read_bytes(), parent)
        self.assertEqual(gate.read_text(encoding="utf-8"), before)

    def test_run_update_preserves_pin_when_cargo_fails(self) -> None:
        root, gate = self.keep_fixture()
        before = gate.read_text(encoding="utf-8")
        runner = Mock(side_effect=subprocess.CalledProcessError(17, ["cargo", "update"]))
        with patch.object(MODULE, "load_pinned_parent_lock", return_value=self.retained_parent()):
            with self.assertRaises(subprocess.CalledProcessError):
                MODULE.run_update(["cargo"], root, runner)
        self.assertEqual(gate.read_text(encoding="utf-8"), before)

    def test_lock_and_gate_symlinks_are_rejected(self) -> None:
        root, gate = self.keep_fixture()
        lock = root / MODULE.HARNESS_MANIFEST.with_name("Cargo.lock")
        lock.unlink()
        lock.symlink_to(gate)
        with self.assertRaisesRegex(ValueError, "symlink"):
            MODULE.lock_sha(root)
        lock.unlink()
        lock.write_bytes(b"lock\n")
        gate.unlink()
        gate.symlink_to(lock)
        with self.assertRaisesRegex(ValueError, "symlink"):
            MODULE.sync_lock_pin(root, "1" * 64)

from __future__ import annotations
import argparse
import hashlib
import contextlib
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Iterator
from cargo_capacity_guard import (
    run as run_guard,
)


class ExpectedStateBindingUnitFixture(unittest.TestCase):
    def mutation_case(self, stage: str) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            raw = json.dumps({"baseline_bytes": 1 if stage == "cleanup" else 8192,
                              "target": str(target), "metric": "unique-inode-allocated-bytes", "metric_version": 1}).encode()
            state.write_bytes(raw)
            checksum = hashlib.sha256(raw).hexdigest()
            args = argparse.Namespace(target=str(target), target_dir=None, state=str(state), factor=2.0,
                                      dry_run=False, print_json=True, command=["never-run"],
                                      expected_state_sha256=checksum)
            locked = False
            @contextlib.contextmanager
            def held_lock(path: Path) -> Iterator[None]:
                nonlocal locked
                locked = True
                if stage == "locked-read":
                    state.write_bytes(b"{}")
                yield
                locked = False
            native_read = Path.read_bytes
            def read_locked(path: Path) -> bytes:
                self.assertTrue(locked)
                return native_read(path)
            busy_calls = 0
            def busy(path: Path, repo: Path) -> list[str]:
                nonlocal busy_calls
                busy_calls += 1
                if busy_calls == 2:
                    state.write_bytes(b"{}")
                return []
            def report(stream: object, value: str) -> None:
                if stage == "build":
                    state.write_bytes(b"{}")
            def child(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
                state.write_bytes(b"{}")
                return subprocess.CompletedProcess(command, 0)
            with patch('capacity_values._root', return_value=root), \
                    patch('cargo_capacity_guard_lock.GuardLock', side_effect=held_lock), \
                    patch.object(Path, "read_bytes", autospec=True, side_effect=read_locked), \
                    patch('capacity_swiftpm.size_bytes', return_value=8192), \
                    patch('cargo_capacity_guard_lock.busy_processes', side_effect=busy), \
                    patch('cargo_capacity_guard_lock.evict_artifacts') as eviction, \
                    patch('subprocess.run', side_effect=child) as build, \
                    patch('capacity_baseline.save_state') as save, \
                    patch('capacity_values._write_text', side_effect=report):
                with self.assertRaisesRegex(RuntimeError, "SHA256 differs"):
                    run_guard(args)
                eviction.assert_not_called()
                self.assertEqual(build.call_count, int(stage == "post-build"))
                save.assert_not_called()

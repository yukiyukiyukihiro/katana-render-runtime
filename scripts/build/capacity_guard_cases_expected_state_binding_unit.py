from __future__ import annotations
import argparse
import hashlib
import contextlib
import io
import subprocess
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    load_state,
    run as run_guard,
)
import capacity_guard_cases_expected_state_binding_unit_fixture


class ExpectedStateBindingUnitCases(capacity_guard_cases_expected_state_binding_unit_fixture.ExpectedStateBindingUnitFixture):
    def test_verified_state_parses_the_same_single_read_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            raw = b'{"baseline_bytes": 17}'
            state.write_bytes(raw)
            checksum = hashlib.sha256(raw).hexdigest()
            def replace_after_read(path: Path) -> bytes:
                path.write_bytes(b'{"baseline_bytes": 29}')
                return raw
            with patch.object(Path, "read_bytes", autospec=True, side_effect=replace_after_read) as read, \
                    patch.object(Path, "read_text", side_effect=AssertionError("second state read")):
                self.assertEqual(load_state(state, checksum), {"baseline_bytes": 17})
                read.assert_called_once_with(state)

    def test_expected_state_missing_digest_or_json_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                load_state(state, "0" * 64)
            for raw, checksum in ((b"{}", "F" * 64), (b"{}", "0" * 64),
                                  (b"{", hashlib.sha256(b"{").hexdigest()),
                                  (b"[]", hashlib.sha256(b"[]").hexdigest())):
                state.write_bytes(raw)
                with self.subTest(raw=raw, checksum=checksum), self.assertRaises(RuntimeError):
                    load_state(state, checksum)
            saved = state.with_name("saved.json")
            state.rename(saved)
            state.symlink_to(saved)
            with self.assertRaisesRegex(RuntimeError, "symlink"):
                load_state(state, hashlib.sha256(saved.read_bytes()).hexdigest())

    def test_state_mutations_reject_cleanup_build_and_post_build_acceptance(self) -> None:
        for stage in ("locked-read", "cleanup", "build", "post-build"):
            with self.subTest(stage=stage):
                self.mutation_case(stage)

    def test_expected_state_never_records_a_new_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            state.write_bytes(b"{}")
            args = argparse.Namespace(target=str(target), target_dir=None, state=str(state), factor=2.0,
                                      dry_run=False, print_json=True, command=["cargo", "build"],
                                      expected_state_sha256=hashlib.sha256(b"{}").hexdigest())
            with patch('capacity_values._root', return_value=root), \
                    patch('capacity_swiftpm.size_bytes', side_effect=[0, 8192]), \
                    patch('subprocess.run', return_value=subprocess.CompletedProcess(args.command, 0)), \
                    patch('capacity_baseline.save_state') as save, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run_guard(args), 0)
                save.assert_not_called()
            self.assertEqual(state.read_bytes(), b"{}")

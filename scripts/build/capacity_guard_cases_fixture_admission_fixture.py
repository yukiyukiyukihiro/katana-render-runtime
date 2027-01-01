from __future__ import annotations
import argparse
import json
import tempfile
from unittest.mock import patch
from pathlib import Path
from collections.abc import Sequence
from typing import Literal
from cargo_capacity_guard import (
    JsonObject,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
)
import capacity_guard_cases_fixture_alias_fixture


class FixtureAdmissionFixture(capacity_guard_cases_fixture_alias_fixture.FixtureAliasFixture):
    def _assert_bound_library_alias_final_check_fails(self, mutation: Literal["callback", "native-lock", "session-drift"]) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root_check_pending = False
            root_callback_calls = 0
            target = Path(directory).resolve() / "target"
            session = target / "debug/incremental/fixture-abc" / ("s-0000000001-0000001-" + "a" * 25)
            metadata = session / "metadata.rmeta"
            expected: tuple[int, int, int] = (0, 0, 0)
            def verify() -> None:
                nonlocal root_check_pending, root_callback_calls
                if not root_check_pending:
                    return
                root_check_pending = False
                root_callback_calls += 1
                if root_callback_calls != 1:
                    return
                if mutation == "callback":
                    raise RuntimeError("late complete callback failed")
                if mutation == "native-lock":
                    lock = target / ".cargo-lock"
                    lock.unlink()
                    lock.write_bytes(b"replacement lock")
                else:
                    metadata.write_bytes(b"mutated session metadata")
                    value = metadata.stat()
                    if (value.st_ino, value.st_size, value.st_mtime_ns) != expected:
                        raise RuntimeError("session input drift")
            original_identity = ProfileLocks._verify_identities
            def track_identity(epoch: ProfileLocks) -> None:
                nonlocal root_check_pending
                original_identity(epoch)
                root_check_pending = True
            target, profile, proof, protected, selected = self.library_alias_fixture(directory, verify)
            self.assertEqual(selected[0], metadata)
            value = metadata.stat()
            expected = value.st_ino, value.st_size, value.st_mtime_ns
            before = self.file_tree_identity_bytes(target)
            with patch.object(ProfileLocks, "_verify_identities", track_identity):
                code, report = self.library_alias_evict(
                    target, profile, proof, protected, dry_run=mutation == "native-lock",
                )
            self.assertEqual(code, 1, report)
            self.assertEqual(report["deleted_files"], 0)
            if mutation == "native-lock":
                self.assertIn("native lock identity changed", report["error"])
            elif mutation == "session-drift":
                self.assertIn("session input drift", report["error"])
            else:
                self.assertIn("late complete callback failed", report["error"])
            self.assertEqual(root_callback_calls, 1)
            self.assertTrue(all(path.exists() for path in selected))
            after = self.file_tree_identity_bytes(target)
            if mutation == "callback":
                self.assertEqual(after, before)
            elif mutation == "native-lock":
                for path in selected:
                    relative = path.relative_to(target).as_posix()
                    self.assertEqual(after[relative], before[relative])
                self.assertEqual((target / ".cargo-lock").read_bytes(), b"replacement lock")
                self.assertEqual({name: value for name, value in after.items() if name != ".cargo-lock"},
                                 {name: value for name, value in before.items() if name != ".cargo-lock"})
            else:
                changed = b"mutated session metadata"
                expected_after = dict(before)
                for path in selected[:2]:
                    relative = path.relative_to(target).as_posix()
                    device, _inode, _size, _content = expected_after[relative]
                    current = path.stat()
                    expected_after[relative] = (device, current.st_ino, current.st_size, changed)
                self.assertEqual(after, expected_after)

    def require_capacity_fixture(
        self, directory: str, *, over_capacity: bool = False,
        protected: Sequence[Path] = (),
    ) -> tuple[Path, Path, Path, argparse.Namespace]:
        root = Path(directory).resolve()
        target = root / "target"
        target.mkdir()
        if over_capacity:
            (target / "over-capacity").write_bytes(b"x" * 8192)
        state = root / "tmp/.cargo-capacity-guard-v2.json"
        state.parent.mkdir()
        state.write_text(json.dumps({
            "baseline_bytes": 1,
            "metric": "unique-inode-allocated-bytes",
            "metric_version": 1,
            "target": str(target),
        }))
        args = argparse.Namespace(
            target=str(target), target_dir=None, state=str(state), factor=2.0,
            dry_run=False, print_json=True, protected_ref=[str(path) for path in protected],
            require_capacity=True, command=[],
        )
        return root, target, state, args

    @staticmethod
    def _incomplete_admission_report(target: Path) -> JsonObject:
        return {
            "target": str(target), "metric": "unique-inode-allocated-bytes", "metric_version": 1,
            "metric_available": True, "baseline_bytes": 100, "current_bytes": 300,
            "factor": 2.0, "threshold_bytes": 200, "over_capacity": True,
        }

    def _admission_mode_fixture(self, directory: str) -> tuple[Path, Path, Path, Path]:
        root = Path(directory).resolve()
        target = root / "target"
        target.mkdir()
        state = root / "tmp/.cargo-capacity-guard-v2.json"
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({
            "baseline_bytes": 100, "factor": 2.0, "target": str(target),
            "metric": "unique-inode-allocated-bytes", "metric_version": 1,
        }))
        protected = root / "protected.bin"
        protected.write_bytes(b"protected")
        return root, target, state, protected

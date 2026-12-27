"""Windows CI の容量上限と出力所有権の回帰。"""

from __future__ import annotations

from contextlib import ExitStack, redirect_stderr
import io
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

import cargo_capacity_guard as guard
import cargo_capacity_guard_state as state
import windows_coverage_guard as admission


class WindowsCoverageGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        stack = self.enterContext(ExitStack())
        self.log = stack.enter_context(redirect_stderr(io.StringIO()))
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.target = self.root / "target"
        (self.target / "debug/deps").mkdir(parents=True)
        policy = self.root / state.REFERENCE_POLICY
        policy.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).resolve().parents[2] / state.REFERENCE_POLICY, policy)
        self.record = self.root / state.REFERENCE_STATE_PATH
        guard.save_state(self.record, state.create_repository_reference(self.root, self.target))
        stack.enter_context(patch.dict(os.environ, {
            "CI": "true", "GITHUB_ACTIONS": "true", "RUNNER_OS": "Windows",
            "GITHUB_WORKSPACE": str(self.root), "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_REF": "refs/heads/release/verify",
        }, clear=True))
        stack.enter_context(patch.object(Path, "cwd", return_value=self.root))
        self.metadata = stack.enter_context(patch.object(guard, "resolve_target", return_value=self.target))
        self.activity = stack.enter_context(patch.object(admission, "require_idle"))
        self.usage = stack.enter_context(patch.object(admission, "allocated_bytes", return_value=512))

    def test_idle_empty_profile(self) -> None:
        (self.target / "llvm-cov-target").mkdir()
        self.usage.return_value = state.REFERENCE_THRESHOLD_BYTES
        with admission.admitted(self.root):
            self.assertTrue((self.target / "debug/.cargo-lock").is_file())
        self.assertEqual(self.activity.call_count, 2)
        self.assertEqual(self.usage.call_count, 2)
        self.assertIn(str(state.REFERENCE_THRESHOLD_BYTES), self.log.getvalue())

    def rejected(self, text: str) -> None:
        with ExitStack() as stack:
            self.assertRaisesRegex(RuntimeError, text, stack.enter_context, admission.admitted(self.root))

    def test_rejects_shared_target_and_non_hosted_runner(self) -> None:
        with patch.dict(os.environ, {"CARGO_CAPACITY_PROTECTED_REFS": "[]"}):
            self.rejected("shared")
        with patch.dict(os.environ, {"RUNNER_ENVIRONMENT": "self-hosted"}):
            self.rejected("dedicated")
        self.metadata.return_value = self.root
        self.rejected("noncanonical")

    def test_missing_or_replaced_reference(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "changed coverage inputs"), admission.admitted(self.root):
            self.record.unlink()
        self.rejected("missing capacity state")

    def test_previous_profile_cannot_be_cleaned(self) -> None:
        path = self.target / "llvm-cov-target/previous.profraw"
        path.parent.mkdir()
        path.write_bytes(b"profile")
        self.rejected("existing coverage output")
        self.assertEqual(path.read_bytes(), b"profile")

    def test_activity_before_and_during_lock(self) -> None:
        for failures in ([RuntimeError("active")], [None, RuntimeError("active")]):
            self.activity.side_effect = failures
            self.rejected("active")

    def test_capacity_before_and_after(self) -> None:
        self.usage.return_value = state.REFERENCE_THRESHOLD_BYTES + 1
        self.rejected("exceeds fixed capacity")
        self.usage.side_effect = [0, state.REFERENCE_THRESHOLD_BYTES + 1]
        with self.assertRaisesRegex(RuntimeError, "exceeds fixed capacity"), admission.admitted(self.root):
            self.assertTrue(self.target.exists())

    def test_reparse_point_or_lock_replacement(self) -> None:
        with patch.object(Path, "lstat", return_value=Mock(st_file_attributes=1024)), \
                self.assertRaisesRegex(RuntimeError, "invalid coverage path"):
            admission._identity(self.target)
        with patch("os.path.samestat", return_value=False):
            self.rejected("lock identity differs")

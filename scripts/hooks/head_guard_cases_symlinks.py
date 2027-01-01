from __future__ import annotations
import os
import stat
import unittest
from pathlib import Path
from unittest.mock import patch
import pre_push_head_guard as subject
from verify_push_issue import ContractViolation
from head_guard_cases_fixture import HeadGuardFixtureBase


class HeadGuardSymlinksTest(HeadGuardFixtureBase):
    @unittest.skipUnless(hasattr(Path, "symlink_to"), "symlinks are required")
    def test_rejects_symlink_target_that_differs_from_head(self) -> None:
        tracked = self.repository / "link.txt"
        tracked.symlink_to("first-target")
        self.git("add", "link.txt")
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "-m",
            "symlink",
        )
        current_head = self.git("rev-parse", "HEAD")
        tracked.unlink()
        tracked.symlink_to("second-target")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_accepts_git_materialized_symlink_when_core_symlinks_is_false(self) -> None:
        tracked, current_head = self.commit_symlink_blob()
        self.git("config", "core.symlinks", "false")
        self.git("checkout-index", "--force", "--", "link.txt")
        self.assertTrue(stat.S_ISREG(tracked.lstat().st_mode))
        self.assertEqual(tracked.read_bytes(), b"first-target")

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_rejects_regular_symlink_placeholder_when_core_symlinks_is_true(self) -> None:
        tracked, current_head = self.commit_symlink_blob()
        self.git("config", "core.symlinks", "true")
        tracked.write_bytes(b"first-target")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_regular_symlink_placeholder_when_core_symlinks_is_unset(self) -> None:
        tracked, current_head = self.commit_symlink_blob()
        with patch.dict(
            os.environ,
            {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"},
        ):
            self.git("config", "core.symlinks", "true")
            self.git("config", "--unset", "core.symlinks")
            tracked.write_bytes(b"first-target")

            with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
                subject.validate_push_head(
                    self.update(local_sha=current_head), current_head, self.repository
                )

    def test_rejects_modified_regular_symlink_placeholder_when_core_symlinks_is_false(
        self,
    ) -> None:
        tracked, current_head = self.commit_symlink_blob()
        self.git("config", "core.symlinks", "false")
        tracked.write_bytes(b"tampered-target")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_nonignored_untracked_quality_input(self) -> None:
        (self.repository / "untracked.py").write_text("good\n", encoding="utf-8")

        with self.assertRaisesRegex(ContractViolation, "未追跡ファイル"):
            subject.validate_push_head(self.update(), self.head, self.repository)

    def test_allows_ignored_quality_outputs(self) -> None:
        exclude = self.repository / ".git" / "info" / "exclude"
        exclude.write_text("target/\n", encoding="utf-8")
        generated = self.repository / "target" / "generated.txt"
        generated.parent.mkdir()
        generated.write_text("output\n", encoding="utf-8")

        subject.validate_push_head(self.update(), self.head, self.repository)

    def test_rechecks_worktree_after_quality_gate(self) -> None:
        subject.validate_push_head(self.update(), self.head, self.repository)
        (self.repository / "tracked.txt").write_text("changed during check\n", encoding="utf-8")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(self.update(), self.head, self.repository)

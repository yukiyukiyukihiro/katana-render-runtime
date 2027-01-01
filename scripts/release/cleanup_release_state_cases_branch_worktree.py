from __future__ import annotations
from pathlib import Path
import cleanup_release_state as subject
import cleanup_release_state_cases_cleanup_release_state_fixture


class BranchWorktreeCases(cleanup_release_state_cases_cleanup_release_state_fixture.CleanupReleaseStateFixture):
    def test_remote_delete_requires_explicit_cli_opt_in(self) -> None:
        self.assertFalse(subject._parse_arguments(["--version", "v9.9.9"]).delete_remote)
        self.assertTrue(
            subject._parse_arguments(
                ["--version", "v9.9.9", "--delete-remote"]
            ).delete_remote
        )

    def test_refuses_cleanup_before_public_release(self) -> None:
        self.create_release_branch(merge=True)
        with self.assertRaisesRegex(subject.CleanupError, "公開"):
            self.cleanup(published=False)
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))

    def test_refuses_mismatched_version_and_release_branch_before_mutation(self) -> None:
        self.create_release_branch(merge=True)
        worktree = self.root / "release-worktree"
        self.git("worktree", "add", str(worktree), "release/v9.9.9", cwd=self.repository)

        with self.assertRaisesRegex(subject.CleanupError, "version.*一致しません"):
            subject.cleanup_release_state(
                repository=self.repository,
                version="v9.9.9-other",
                release_branch="release/v9.9.9",
                remote="origin",
                default_branch="master",
                release_checker=lambda _version: True,
            )

        self.assertTrue(worktree.exists())
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))
        local = self.git("branch", "--list", "release/v9.9.9", cwd=self.repository).stdout
        self.assertNotEqual(local.strip(), "")

    def test_switches_to_default_and_deletes_merged_local_and_remote_branch(self) -> None:
        self.create_release_branch(merge=True)
        self.git("switch", "release/v9.9.9", cwd=self.repository)
        actions = self.cleanup(delete_remote=True)
        current = self.git("branch", "--show-current", cwd=self.repository).stdout.strip()
        local = self.git("branch", "--list", "release/v9.9.9", cwd=self.repository).stdout
        self.assertEqual(current, "master")
        self.assertEqual(local.strip(), "")
        self.assertFalse(self.remote_branch_exists("release/v9.9.9"))
        self.assertIn("pulled origin/master with --ff-only", actions)
        self.assertIn("remote branch release/v9.9.9 deleted", actions)

    def test_default_cleanup_preserves_remote_and_deletes_merged_local_branch(self) -> None:
        self.create_release_branch(merge=True)
        self.git("switch", "release/v9.9.9", cwd=self.repository)

        actions = self.cleanup()

        local = self.git("branch", "--list", "release/v9.9.9", cwd=self.repository).stdout
        self.assertEqual(local.strip(), "")
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))
        self.assertIn("remote branch release/v9.9.9 preserved", actions)

    def test_retains_unmerged_branch(self) -> None:
        self.create_release_branch(merge=False)
        with self.assertRaisesRegex(subject.CleanupError, "未統合"):
            self.cleanup()
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))
        local = self.git("branch", "--list", "release/v9.9.9", cwd=self.repository).stdout
        self.assertNotEqual(local.strip(), "")

    def test_refuses_cleanup_when_local_release_tip_is_unpushed(self) -> None:
        self.create_release_branch(merge=True)
        self.git("switch", "release/v9.9.9", cwd=self.repository)
        (self.repository / "unpushed.txt").write_text("unpushed\n", encoding="utf-8")
        self.git("add", "unpushed.txt", cwd=self.repository)
        self.git("commit", "-m", "unpushed release change", cwd=self.repository)
        self.git("switch", "master", cwd=self.repository)

        with self.assertRaisesRegex(subject.CleanupError, "未統合"):
            self.cleanup()

        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))
        local = self.git("branch", "--list", "release/v9.9.9", cwd=self.repository).stdout
        self.assertNotEqual(local.strip(), "")
        preserved = self.git(
            "show",
            "release/v9.9.9:unpushed.txt",
            cwd=self.repository,
        ).stdout
        self.assertEqual(preserved, "unpushed\n")

    def test_allows_ignored_ci_output_in_current_worktree(self) -> None:
        self.create_release_branch(merge=True)
        exclude = Path(
            self.git("rev-parse", "--git-path", "info/exclude", cwd=self.repository).stdout.strip()
        )
        if not exclude.is_absolute():
            exclude = self.repository / exclude
        exclude.write_text("target/\n", encoding="utf-8")
        (self.repository / "target" / "package").mkdir(parents=True)
        (self.repository / "target" / "package" / "artifact.crate").write_text(
            "generated\n", encoding="utf-8"
        )

        actions = self.cleanup(delete_remote=True)

        self.assertIn("remote branch release/v9.9.9 deleted", actions)
        self.assertTrue((self.repository / "target" / "package" / "artifact.crate").exists())

    def test_retains_dirty_linked_worktree(self) -> None:
        self.create_release_branch(merge=True)
        worktree = self.root / "release-worktree"
        self.git("worktree", "add", str(worktree), "release/v9.9.9", cwd=self.repository)
        (worktree / "dirty.txt").write_text("dirty\n", encoding="utf-8")
        with self.assertRaisesRegex(subject.CleanupError, "dirty"):
            self.cleanup()
        self.assertTrue(worktree.exists())
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))

    def test_retains_linked_worktree_with_ignored_files(self) -> None:
        self.create_release_branch(merge=True)
        worktree = self.root / "release-worktree"
        self.git("worktree", "add", str(worktree), "release/v9.9.9", cwd=self.repository)
        exclude = Path(
            self.git("rev-parse", "--git-path", "info/exclude", cwd=worktree).stdout.strip()
        )
        exclude.write_text("local-data/\n", encoding="utf-8")
        (worktree / "local-data").mkdir()
        (worktree / "local-data" / "state.json").write_text("local\n", encoding="utf-8")

        with self.assertRaisesRegex(subject.CleanupError, "dirty"):
            self.cleanup()

        self.assertTrue(worktree.exists())
        self.assertTrue((worktree / "local-data" / "state.json").exists())
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))

    def test_removes_clean_merged_linked_worktree(self) -> None:
        self.create_release_branch(merge=True)
        worktree = self.root / "release-worktree"
        self.git("worktree", "add", str(worktree), "release/v9.9.9", cwd=self.repository)
        actions = self.cleanup(delete_remote=True)
        self.assertFalse(worktree.exists())
        self.assertFalse(self.remote_branch_exists("release/v9.9.9"))
        self.assertTrue(any(action.startswith("worktree ") for action in actions))

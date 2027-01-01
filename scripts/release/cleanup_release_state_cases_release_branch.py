from __future__ import annotations
import release_cleanup_git
import subprocess
from unittest import mock
from pathlib import Path
import cleanup_release_state as subject
import cleanup_release_state_cases_cleanup_release_state_fixture


class ReleaseBranchCases(cleanup_release_state_cases_cleanup_release_state_fixture.CleanupReleaseStateFixture):
    def test_retains_locked_linked_worktree(self) -> None:
        self.create_release_branch(merge=True)
        worktree = self.root / "release-worktree"
        self.git("worktree", "add", str(worktree), "release/v9.9.9", cwd=self.repository)
        self.git("worktree", "lock", str(worktree), cwd=self.repository)
        with self.assertRaisesRegex(subject.CleanupError, "locked"):
            self.cleanup()
        self.assertTrue(worktree.exists())
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))

    def test_fetches_release_branch_when_remote_refspec_is_narrow(self) -> None:
        self.create_release_branch(merge=True)
        self.git("config", "--unset-all", "remote.origin.fetch", cwd=self.repository)
        self.git(
            "config",
            "--add",
            "remote.origin.fetch",
            "+refs/heads/master:refs/remotes/origin/master",
            cwd=self.repository,
        )
        self.git(
            "update-ref",
            "-d",
            "refs/remotes/origin/release/v9.9.9",
            cwd=self.repository,
        )
        self.cleanup(delete_remote=True)
        self.assertFalse(self.remote_branch_exists("release/v9.9.9"))

    def test_refreshes_stale_release_tracking_ref_before_ancestry_audit(self) -> None:
        self.create_release_branch(merge=True)
        self.git("switch", "-c", "stale-tracking-ref", cwd=self.repository)
        (self.repository / "stale.txt").write_text("stale\n", encoding="utf-8")
        self.git("add", "stale.txt", cwd=self.repository)
        self.git("commit", "-m", "stale tracking ref", cwd=self.repository)
        stale_sha = self.git("rev-parse", "HEAD", cwd=self.repository).stdout.strip()
        self.git("switch", "master", cwd=self.repository)
        self.git(
            "update-ref",
            "refs/remotes/origin/release/v9.9.9",
            stale_sha,
            cwd=self.repository,
        )

        actions = self.cleanup(delete_remote=True)

        self.assertIn("remote branch release/v9.9.9 deleted", actions)
        self.assertFalse(self.remote_branch_exists("release/v9.9.9"))

    def test_refuses_remote_delete_when_branch_advances_after_audit(self) -> None:
        self.create_release_branch(merge=True)
        racing_repository = self.root / "racing-repository"
        self.git("clone", str(self.remote), str(racing_repository), cwd=self.root)
        self.git("config", "user.name", "Racing Test", cwd=racing_repository)
        self.git("config", "user.email", "racing@example.com", cwd=racing_repository)
        self.git("switch", "release/v9.9.9", cwd=racing_repository)
        (racing_repository / "raced.txt").write_text("raced\n", encoding="utf-8")
        self.git("add", "raced.txt", cwd=racing_repository)
        self.git("commit", "-m", "advance release branch", cwd=racing_repository)

        original_run_git = subject._run_git

        def advance_before_delete(
            repository: Path, *arguments: str, **kwargs: bool
        ) -> subprocess.CompletedProcess[str]:
            if arguments[:1] == ("push",) and any(
                argument.startswith("--force-with-lease=") for argument in arguments
            ):
                self.git("push", "origin", "release/v9.9.9", cwd=racing_repository)
            return original_run_git(repository, *arguments, **kwargs)

        with mock.patch.object(release_cleanup_git, "_run_git", side_effect=advance_before_delete):
            with self.assertRaisesRegex(subject.CleanupError, "push .* failed"):
                self.cleanup(delete_remote=True)
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))

    def test_refuses_cleanup_when_push_url_targets_different_repository_at_same_sha(self) -> None:
        self.create_release_branch(merge=True)
        push_remote = self.root / "push-remote.git"
        self.git("init", "--bare", "--initial-branch=master", str(push_remote), cwd=self.root)
        self.git("remote", "add", "push-target", str(push_remote), cwd=self.repository)
        self.git("push", "push-target", "master", cwd=self.repository)
        self.git("push", "push-target", "release/v9.9.9", cwd=self.repository)
        self.git(
            "remote",
            "set-url",
            "--add",
            "--push",
            "origin",
            str(push_remote),
            cwd=self.repository,
        )

        with self.assertRaisesRegex(subject.CleanupError, "push URL.*異なるrepository"):
            self.cleanup(delete_remote=True)

        local = self.git("branch", "--list", "release/v9.9.9", cwd=self.repository).stdout
        self.assertNotEqual(local.strip(), "")
        self.assertTrue(self.remote_branch_exists("release/v9.9.9"))

    def test_allows_equivalent_fetch_and_push_urls_for_same_repository(self) -> None:
        self.create_release_branch(merge=True)
        self.git(
            "remote",
            "set-url",
            "--add",
            "--push",
            "origin",
            self.remote.resolve().as_uri(),
            cwd=self.repository,
        )

        actions = self.cleanup(delete_remote=True)

        self.assertIn("remote branch release/v9.9.9 deleted", actions)
        self.assertFalse(self.remote_branch_exists("release/v9.9.9"))

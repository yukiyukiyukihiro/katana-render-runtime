from __future__ import annotations
import subprocess
import tempfile
import unittest
from pathlib import Path
from cleanup_release_state_cases_support import GIT_FIXTURE_ENVIRONMENT, isolate_git_fixture_environment
import cleanup_release_state as subject


class CleanupReleaseStateFixture(unittest.TestCase):
    _GIT_FIXTURE_ENVIRONMENT = GIT_FIXTURE_ENVIRONMENT

    def git(self, *arguments: str, cwd: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
        )

    def setUp(self) -> None:
        isolate_git_fixture_environment(self)
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.remote = self.root / "remote.git"
        self.repository = self.root / "repository"
        self.git("init", "--bare", "--initial-branch=master", str(self.remote), cwd=self.root)
        self.git("init", "--initial-branch=master", str(self.repository), cwd=self.root)
        self.git("config", "user.name", "Cleanup Test", cwd=self.repository)
        self.git("config", "user.email", "cleanup@example.com", cwd=self.repository)
        (self.repository / "README.md").write_text("base\n", encoding="utf-8")
        self.git("add", "README.md", cwd=self.repository)
        self.git("commit", "-m", "initial", cwd=self.repository)
        self.git("remote", "add", "origin", str(self.remote), cwd=self.repository)
        self.git("push", "-u", "origin", "master", cwd=self.repository)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def create_release_branch(self, *, merge: bool) -> None:
        self.git("switch", "-c", "release/v9.9.9", cwd=self.repository)
        (self.repository / "release.txt").write_text("release\n", encoding="utf-8")
        self.git("add", "release.txt", cwd=self.repository)
        self.git("commit", "-m", "release", cwd=self.repository)
        self.git("push", "-u", "origin", "release/v9.9.9", cwd=self.repository)
        self.git("switch", "master", cwd=self.repository)
        if merge:
            self.git(
                "merge",
                "--no-ff",
                "release/v9.9.9",
                "-m",
                "merge release",
                cwd=self.repository,
            )
            self.git("push", "origin", "master", cwd=self.repository)

    def cleanup(
        self,
        *,
        published: bool = True,
        delete_remote: bool = False,
    ) -> list[str]:
        return subject.cleanup_release_state(
            repository=self.repository,
            version="v9.9.9",
            release_branch="release/v9.9.9",
            remote="origin",
            default_branch="master",
            delete_remote=delete_remote,
            release_checker=lambda _version: published,
        )

    def remote_branch_exists(self, branch: str) -> bool:
        result = subprocess.run(
            ["git", "ls-remote", "--exit-code", "--heads", "origin", branch],
            cwd=self.repository,
            capture_output=True,
            text=True,
            check=False,
        )
        return result.returncode == 0

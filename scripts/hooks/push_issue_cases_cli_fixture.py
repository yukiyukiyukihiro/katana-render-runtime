from __future__ import annotations
import os
import shutil
import stat
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
import verify_push_issue as subject
from push_issue_cases_push_remote import PushIssuePushRemoteBase


class PushIssueCliFixtureBase(PushIssuePushRemoteBase):
    def prepare_cli_repository(
        self,
        repository: Path,
        binary_directory: Path,
        *,
        remote_push_urls: tuple[tuple[str, str], ...],
        tracking_remote: str,
    ) -> tuple[Callable[..., str], str, dict[str, str]]:
        """Build a local base branch with fixture remotes and transport."""
        repository.mkdir(parents=True, exist_ok=True)
        binary_directory.mkdir(parents=True, exist_ok=True)

        def git(*arguments: str) -> str:
            result = subprocess.run(
                ["git", *arguments],
                cwd=repository,
                check=True,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip()

        git("init", "--initial-branch=master")
        git("config", "user.name", "Issue Contract Test")
        git("config", "user.email", "issue@example.com")
        (repository / "base.txt").write_text("base\n", encoding="utf-8")
        git("add", "base.txt")
        git("commit", "-m", "initial")
        base_sha = git("rev-parse", "HEAD")
        for remote, push_url in remote_push_urls:
            self.configure_live_fetch_remote(
                repository,
                remote=remote,
                push_url=push_url,
            )
            tracking_ref = f"refs/remotes/{remote}/master"
            git("update-ref", tracking_ref, base_sha)
            git("symbolic-ref", f"refs/remotes/{remote}/HEAD", tracking_ref)
        self.install_fake_push_remote_git(binary_directory)
        environment = os.environ.copy()
        environment["PATH"] = f"{binary_directory}:{environment['PATH']}"
        real_git = shutil.which("git")
        if real_git is None:
            raise RuntimeError("git executable is required for this fixture")
        environment["KRR_TEST_REAL_GIT"] = real_git
        environment["KRR_TEST_PUSH_REMOTE_REF"] = f"refs/remotes/{tracking_remote}/master"
        return git, base_sha, environment

    @staticmethod
    def create_cli_topic(
        repository: Path,
        git: Callable[..., str],
        *,
        branch: str,
        filename: str = "topic.txt",
        commit_arguments: tuple[str, ...],
    ) -> str:
        git("switch", "-c", branch)
        (repository / filename).write_text("topic\n", encoding="utf-8")
        git("add", filename)
        git("commit", *commit_arguments)
        return git("rev-parse", "HEAD")

    @staticmethod
    def install_fake_open_issue_gh(
        binary_directory: Path,
        *,
        expected_repository: str | None = None,
    ) -> None:
        repository_check = (
            f'test "$5" = "{expected_repository}" || exit 21\n'
            if expected_repository is not None
            else ""
        )
        fake_gh = binary_directory / "gh"
        fake_gh.write_text(
            "#!/bin/sh\n"
            f"{repository_check}"
            "printf '%s\\n' "
            "'{\"number\":64,\"state\":\"OPEN\",\"body\":\"Issue body\","
            "\"url\":\"https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64\"}'\n",
            encoding="utf-8",
        )
        fake_gh.chmod(fake_gh.stat().st_mode | stat.S_IXUSR)

    def run_cli_with_push_input(
        self,
        repository: Path,
        environment: dict[str, str],
        push_input: str | None = None,
        *,
        arguments: tuple[str, ...] = (),
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(Path(subject.__file__)), *arguments],
            cwd=repository,
            env=environment,
            input=push_input,
            capture_output=True,
            text=True,
            check=False,
        )

    def create_topic_push_fixture(
        self,
        repository: Path,
        binary_directory: Path,
    ) -> tuple[str, dict[str, str]]:
        """Create the common topic branch and fake Git transport for CLI tests."""
        git, _, environment = self.prepare_cli_repository(
            repository,
            binary_directory,
            remote_push_urls=(
                (
                    "origin",
                    "https://github.com/HiroyukiFuruno/katana-render-runtime.git",
                ),
            ),
            tracking_remote="origin",
        )
        topic_sha = self.create_cli_topic(
            repository,
            git,
            branch="topic",
            commit_arguments=("-m", "feat: missing Issue reference"),
        )
        return topic_sha, environment

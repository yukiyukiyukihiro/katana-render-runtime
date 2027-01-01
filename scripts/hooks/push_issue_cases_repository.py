from __future__ import annotations
import subprocess
import unittest
from collections.abc import Callable, Sequence
from pathlib import Path
from git_fixture_environment import GIT_FIXTURE_ENVIRONMENT, isolate_git_fixture_environment
import verify_push_issue as subject


class PushIssueRepositoryBase(unittest.TestCase):
    _GIT_FIXTURE_ENVIRONMENT = GIT_FIXTURE_ENVIRONMENT

    def setUp(self) -> None:
        """Keep temporary Git fixtures outside a caller's hook repository."""
        isolate_git_fixture_environment(self)

    @staticmethod
    def configure_live_fetch_remote(
        repository: Path,
        *,
        remote: str,
        push_url: str,
    ) -> None:
        """Give CLI tests a local fetch endpoint and a GitHub-shaped push endpoint."""
        remote_repository = repository.parent / f"{repository.name}-{remote}.git"
        subprocess.run(
            ["git", "init", "--bare", "--initial-branch=master", remote_repository],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "remote", "add", remote, str(remote_repository)],
            cwd=repository,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "push", remote, "HEAD:refs/heads/master"],
            cwd=repository,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "remote", "set-url", "--push", remote, push_url],
            cwd=repository,
            check=True,
            capture_output=True,
            text=True,
        )

    def prepare_local_history_repository(
        self,
        repository: Path,
        *,
        initial_branch: str | None = None,
        baseline_files: tuple[tuple[str, str], ...] = (("README.md", "baseline\n"),),
    ) -> str:
        """Create the shared local-Git baseline used by provenance tests."""
        init_arguments = ["git", "init", "-q"]
        if initial_branch is not None:
            init_arguments.extend(["--initial-branch", initial_branch])
        subprocess.run(init_arguments, cwd=repository, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repository, check=True)
        subprocess.run(["git", "config", "user.name", "Hook test"], cwd=repository, check=True)
        for relative_path, contents in baseline_files:
            path = repository / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents, encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=repository, check=True)
        subprocess.run(["git", "commit", "-qm", "baseline"], cwd=repository, check=True)
        return subject._run_git(repository, "rev-parse", "HEAD")

    @staticmethod
    def local_fixture_git(repository: Path) -> Callable[..., str]:
        def git(*arguments: str) -> str:
            return subject._run_git(repository, *arguments)

        return git

    def assert_renamed_closed_reference_rejected(
        self,
        *,
        issue_commit: str,
        net_paths: list[str],
        commit_paths: Callable[[str], Sequence[str]],
        commit_surviving_paths: Callable[[str, Sequence[str]], Sequence[str]],
    ) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "rename先"):
            self.effective_issues_for_closed_reference(
                issue_commit=issue_commit,
                net_paths=net_paths,
                commit_paths=commit_paths,
                commit_surviving_paths=commit_surviving_paths,
            )

    def effective_issues_for_closed_reference(
        self,
        *,
        issue_commit: str,
        net_paths: Sequence[str],
        commit_paths: Callable[[str], Sequence[str]],
        commit_surviving_paths: Callable[[str, Sequence[str]], Sequence[str]],
    ) -> set[int]:
        return subject._effective_release_issue_numbers(
            repository="HiroyukiFuruno/katana-render-runtime",
            references_by_commit=[(issue_commit, {64})],
            net_paths=net_paths,
            issue_loader=lambda number: self.issue(number, state="CLOSED"),
            commit_paths=commit_paths,
            commit_surviving_paths=commit_surviving_paths,
        )

    def issue(
        self,
        number: int = 64,
        *,
        state: str = "OPEN",
        body: str = "Issue body",
    ) -> subject.Issue:
        return subject.Issue(
            number=number,
            state=state,
            body=body,
            url=f"https://github.com/HiroyukiFuruno/katana-render-runtime/issues/{number}",
            updated_at="2026-08-29T03:03:00Z",
        )

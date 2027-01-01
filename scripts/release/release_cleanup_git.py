from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


class CleanupError(RuntimeError):
    pass


ReleaseChecker = Callable[[str], bool]


@dataclass(frozen=True)
class Worktree:
    path: Path
    branch: str | None
    locked: bool


@dataclass(frozen=True)
class RemoteBinding:
    remote: str
    fetch_url: str
    push_url: str
    identity: str
    github_repository: str | None


def _run_git(
    repository: Path,
    *arguments: str,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *arguments],
        cwd=repository,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise CleanupError(f"git {' '.join(arguments)} failed: {detail}")
    return result


def _ref_exists(repository: Path, reference: str) -> bool:
    return (
        _run_git(repository, "show-ref", "--verify", "--quiet", reference, check=False).returncode
        == 0
    )


def _remote_branch_exists(repository: Path, remote_url: str, branch: str) -> bool:
    result = _run_git(
        repository,
        "ls-remote",
        "--exit-code",
        "--heads",
        remote_url,
        branch,
        check=False,
    )
    if result.returncode not in (0, 2):
        detail = result.stderr.strip() or result.stdout.strip()
        raise CleanupError(f"remote branch audit failed: {detail}")
    return result.returncode == 0


def _fetch_remote_branch(repository: Path, remote_url: str, remote: str, branch: str) -> None:
    _run_git(
        repository,
        "fetch",
        remote_url,
        f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}",
    )


def _remote_branch_sha(repository: Path, remote: str, branch: str) -> str:
    result = _run_git(
        repository,
        "rev-parse",
        f"refs/remotes/{remote}/{branch}",
    )
    return result.stdout.strip()


def _is_ancestor(repository: Path, ancestor: str, descendant: str) -> bool:
    result = _run_git(
        repository,
        "merge-base",
        "--is-ancestor",
        ancestor,
        descendant,
        check=False,
    )
    if result.returncode not in (0, 1):
        detail = result.stderr.strip() or result.stdout.strip()
        raise CleanupError(f"merge-base audit failed: {detail}")
    return result.returncode == 0


def _worktrees(repository: Path) -> list[Worktree]:
    output = _run_git(repository, "worktree", "list", "--porcelain").stdout
    worktrees: list[Worktree] = []
    fields: dict[str, str] = {}

    def append_worktree() -> None:
        if "worktree" not in fields:
            return
        branch_ref = fields.get("branch")
        worktrees.append(
            Worktree(
                path=Path(fields["worktree"]).resolve(),
                branch=branch_ref.removeprefix("refs/heads/") if branch_ref else None,
                locked="locked" in fields,
            )
        )

    for line in [*output.splitlines(), ""]:
        if not line:
            append_worktree()
            fields = {}
            continue
        key, _, value = line.partition(" ")
        fields[key] = value
    return worktrees

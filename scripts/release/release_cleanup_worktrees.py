from __future__ import annotations
import release_cleanup_git

from pathlib import Path
from release_cleanup_git import CleanupError, _ref_exists


def _switch_and_update_default(
    repository: Path,
    remote: str,
    remote_url: str,
    default_branch: str,
    actions: list[str],
) -> None:
    current_branch = release_cleanup_git._run_git(repository, "branch", "--show-current").stdout.strip()
    if current_branch != default_branch:
        if _ref_exists(repository, f"refs/heads/{default_branch}"):
            release_cleanup_git._run_git(repository, "switch", default_branch)
        else:
            release_cleanup_git._run_git(
                repository,
                "switch",
                "--track",
                "-c",
                default_branch,
                f"{remote}/{default_branch}",
            )
        actions.append(f"switched to {default_branch}")
    release_cleanup_git._run_git(repository, "pull", "--ff-only", remote_url, default_branch)
    actions.append(f"pulled {remote}/{default_branch} with --ff-only")


def _validate_release_target(version: str, release_branch: str) -> None:
    expected_branch = f"release/{version}"
    if release_branch != expected_branch:
        raise CleanupError(
            f"release branch {release_branch}がversion {version}と一致しません"
        )


def _worktree_status(
    repository: Path,
    worktree: Path,
    *,
    include_ignored: bool = False,
) -> str:
    """Return entries that make a worktree unsafe to remove."""
    arguments = [
        "-C",
        str(worktree),
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    ]
    if include_ignored:
        arguments.append("--ignored")
    return release_cleanup_git._run_git(
        repository,
        *arguments,
    ).stdout.strip()

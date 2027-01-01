from __future__ import annotations
import push_git

import subprocess
from pathlib import Path
from push_contract_types import ContractViolation, _require_sha
from push_updates import _is_remote_ref
from push_remote_urls import _repository_name


def _run_remote_git(
    repository: Path,
    failure_message: str,
    *arguments: str,
) -> str:
    """Run a network Git operation without exposing remote diagnostics."""
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=repository,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        raise ContractViolation(failure_message) from None
    if result.returncode != 0:
        raise ContractViolation(failure_message)
    return result.stdout.strip()


def _parse_remote_default_head(raw: str) -> tuple[str, str]:
    """Parse a live `git ls-remote --symref <url> HEAD` response strictly."""
    lines = raw.splitlines()
    if len(lines) != 2:
        raise ContractViolation("push remoteのdefault branch応答が不正です")
    symbolic, head = lines
    symbolic_parts = symbolic.split("\t")
    head_parts = head.split("\t")
    if (
        len(symbolic_parts) != 2
        or symbolic_parts[1] != "HEAD"
        or not symbolic_parts[0].startswith("ref: refs/heads/")
        or len(head_parts) != 2
        or head_parts[1] != "HEAD"
    ):
        raise ContractViolation("push remoteのdefault branch応答が不正です")
    branch = symbolic_parts[0].removeprefix("ref: refs/heads/")
    if not _is_remote_ref(f"refs/heads/{branch}"):
        raise ContractViolation("push remoteのdefault branch名が不正です")
    return branch, _require_sha(head_parts[0], "push remoteのdefault branch SHA")


def _live_remote_default_head(repository: Path, pushed_remote_url: str) -> tuple[str, str]:
    return _parse_remote_default_head(
        _run_remote_git(
            repository,
            "push remoteのdefault branch取得に失敗しました",
            "ls-remote",
            "--symref",
            pushed_remote_url,
            "HEAD",
        )
    )


def _bind_remote_default_ref(
    repository: Path,
    *,
    remote: str,
    pushed_remote_url: str,
    repository_name: str,
) -> tuple[str, str]:
    """Fetch and bind the validation range to the remote's current default tip.

    The local tracking ref may be stale when pre-push starts.  Read the remote
    default branch, fetch that exact branch into its tracking ref, then read it
    again so a concurrent default-branch advance fails closed rather than
    validating against an obsolete range.
    """
    try:
        pushed_repository = _repository_name(pushed_remote_url)
    except ContractViolation:
        raise ContractViolation("push remoteのGitHub repositoryを判定できません") from None
    if pushed_repository.casefold() != repository_name.casefold():
        raise ContractViolation("push remoteと対象GitHub repositoryが一致しません")
    branch, expected_sha = _live_remote_default_head(repository, pushed_remote_url)
    default_ref = f"refs/remotes/{remote}/{branch}"
    _run_remote_git(
        repository,
        "push remoteのdefault branch fetchに失敗しました",
        "fetch",
        "--no-tags",
        "--no-write-fetch-head",
        pushed_remote_url,
        f"+refs/heads/{branch}:{default_ref}",
    )
    fetched_sha = _require_sha(
        push_git._run_git(repository, "rev-parse", default_ref),
        "push remoteのfetch済default branch SHA",
    )
    current_branch, current_sha = _live_remote_default_head(repository, pushed_remote_url)
    if (
        current_branch != branch
        or current_sha != expected_sha
        or fetched_sha != current_sha
    ):
        raise ContractViolation(
            "push remoteのdefault branchが検証中に更新されたためpushを中止します"
        )
    return branch, f"{remote}/{branch}"

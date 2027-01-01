from __future__ import annotations

import subprocess
from pathlib import Path
from push_contract_types import ContractViolation, _ZERO_SHA, _require_sha


def _run_git(repository: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "--no-replace-objects", *arguments],
        cwd=repository,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ContractViolation(f"git {' '.join(arguments)} failed: {detail}")
    return result.stdout.strip()


def _is_ancestor(repository: Path, ancestor: str, descendant: str) -> bool:
    """fast-forward関係を判定し、Git実行失敗は拒否する。"""
    result = subprocess.run(
        ["git", "--no-replace-objects", "merge-base", "--is-ancestor", ancestor, descendant],
        cwd=repository,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise ContractViolation("push rangeのancestor判定に失敗しました")


def push_validation_range_base(
    repository: Path,
    *,
    remote_sha: str,
    local_sha: str,
    default_range_base: str,
) -> str:
    """通常のfast-forward pushではremote先端を起点にする。

    feature branchがremote先端より後のlive defaultをmergeした場合は、
    live defaultから到達可能なcommitをIssue検査へ含めない。non-fast-forward
    更新は信頼できる増分範囲を持たないため、live default branchから検証する。
    """
    remote_sha = _require_sha(remote_sha, "push remote SHA")
    local_sha = _require_sha(local_sha, "push local SHA")
    if remote_sha == _ZERO_SHA:
        return default_range_base
    if _is_ancestor(repository, remote_sha, local_sha):
        if _is_ancestor(repository, default_range_base, local_sha) and not _is_ancestor(
            repository, default_range_base, remote_sha
        ):
            return default_range_base
        return remote_sha
    return default_range_base

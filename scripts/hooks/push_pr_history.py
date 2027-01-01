from __future__ import annotations
import push_github

from push_contract_types import ContractViolation, _require_sha
from push_pr_changes import _pr_changed_paths


def _pr_commit_records(
    *,
    repository: str,
    base_sha: str,
    head_sha: str,
) -> list[tuple[str, str]]:
    comparison = push_github._gh_json(
        f"repos/{repository}/compare/{base_sha}...{head_sha}"
    )
    if not isinstance(comparison, dict):
        raise ContractViolation("GitHub compare responseの形式が不正です")
    base_commit = comparison.get("base_commit")
    merge_base_commit = comparison.get("merge_base_commit")
    if not isinstance(base_commit, dict) or not isinstance(merge_base_commit, dict):
        raise ContractViolation("GitHub compare responseにbase/merge-base commitがありません")
    if _require_sha(base_commit.get("sha"), "compare base SHA") != base_sha:
        raise ContractViolation("GitHub compare responseのbase SHAが一致しません")
    _require_sha(merge_base_commit.get("sha"), "compare merge-base SHA")
    status = comparison.get("status")
    ahead_by = comparison.get("ahead_by")
    behind_by = comparison.get("behind_by")
    total_commits = comparison.get("total_commits")
    commits = comparison.get("commits")
    if status not in {"ahead", "behind", "diverged", "identical"}:
        raise ContractViolation("GitHub compare responseのstatusが不正です")
    if not isinstance(ahead_by, int) or ahead_by < 0:
        raise ContractViolation("GitHub compare responseのahead_byが不正です")
    if not isinstance(behind_by, int) or behind_by < 0:
        raise ContractViolation("GitHub compare responseのbehind_byが不正です")
    if not isinstance(total_commits, int) or total_commits < 0:
        raise ContractViolation("GitHub compare responseのtotal_commitsが不正です")
    if not isinstance(commits, list):
        raise ContractViolation("GitHub compare responseのcommitsが不正です")
    # Compare API truncates large commit ranges.  Partial history must never
    # make a trusted success possible.
    if len(commits) != ahead_by or total_commits != ahead_by:
        raise ContractViolation(
            "GitHub compare responseがbase..headの全commitを返していません"
        )
    if ahead_by == 0:
        raise ContractViolation("PR base..headに検証対象commitがありません")
    records: list[tuple[str, str]] = []
    for commit in commits:
        if not isinstance(commit, dict):
            raise ContractViolation("GitHub compare responseのcommitが不正です")
        commit_sha = _require_sha(commit.get("sha"), "compare commit SHA")
        payload = commit.get("commit")
        if not isinstance(payload, dict) or not isinstance(payload.get("message"), str):
            raise ContractViolation("GitHub compare responseのcommit messageが不正です")
        records.append((commit_sha, payload["message"]))
    # GitHub's compare response does not expose head_commit.  The final item
    # is the head tip only after the full base..head range above was verified.
    if records[-1][0] != head_sha:
        raise ContractViolation("GitHub compare responseの最終commitがhead SHAと一致しません")
    return records


def _pr_commit_messages(*, repository: str, base_sha: str, head_sha: str) -> list[str]:
    return [message for _, message in _pr_commit_records(repository=repository, base_sha=base_sha, head_sha=head_sha)]


def _pr_commit_paths(
    repository: str, sha: str,
    commit_cache: dict[str, dict[str, object]] | None = None,
) -> list[str]:
    """Fetch complete immutable paths for one non-merge commit; truncation fails closed."""
    payload: object | None = None if commit_cache is None else commit_cache.get(sha)
    if payload is None:
        payload = push_github._gh_json(f"repos/{repository}/git/commits/{sha}")
    if not isinstance(payload, dict) or _require_sha(payload.get("sha"), "provenance commit SHA") != sha:
        raise ContractViolation("closed Issue参照commitのprovenanceが不正です")
    if commit_cache is not None:
        commit_cache[sha] = payload
    parents = payload.get("parents")
    if not isinstance(parents, list) or len(parents) != 1 or not isinstance(parents[0], dict):
        raise ContractViolation("merge commitのclosed Issue provenanceは判定できません")
    parent_sha = _require_sha(parents[0].get("sha"), "provenance parent SHA")
    return _pr_changed_paths(repository=repository, base_sha=parent_sha, head_sha=sha)

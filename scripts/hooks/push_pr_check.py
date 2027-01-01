from __future__ import annotations

from push_contract_types import (
    ContractViolation,
    IssueLoader,
    TreeEntries,
    _require_repository_name,
    _require_sha,
    is_release_branch,
)
from push_updates import _is_remote_ref
from push_references import issue_numbers
from push_contract import _effective_release_issue_numbers, validate_contract
from push_pr_history import _pr_commit_paths, _pr_commit_records
from push_pr_changes import _pr_changed_paths
from push_pr_ancestry import _pr_surviving_paths_at_head


def _validate_pr_canonical_issue(
    *,
    repository: str,
    number: int,
    issue_loader: IssueLoader,
) -> None:
    issue = issue_loader(number)
    if issue is None:
        raise ContractViolation(f"Issue #{number}を対象repositoryで確認できません")
    if type(issue.number) is not int or issue.number != number:
        raise ContractViolation(f"Issue #{number}のsnapshot番号が一致しません")
    if issue.state != "OPEN":
        raise ContractViolation(f"Issue #{number}はOPENではありません: {issue.state}")
    canonical_url = f"https://github.com/{repository}/issues/{number}"
    if not isinstance(issue.url, str) or issue.url.casefold() != canonical_url.casefold():
        raise ContractViolation(
            f"Issue #{number}は対象repositoryのcanonical Issue URLではありません"
        )


def validate_pr_range(
    *,
    repository: str,
    pr_number: int,
    base_sha: str,
    head_sha: str,
    branch: str,
    issue_loader: IssueLoader,
) -> set[int]:
    """Validate a PR's base..head contract without checking out PR code."""
    repository = _require_repository_name(repository)
    base_sha = _require_sha(base_sha, "PR base SHA")
    head_sha = _require_sha(head_sha, "PR head SHA")
    if pr_number < 1:
        raise ContractViolation("PR番号は正の整数である必要があります")
    if not _is_remote_ref(f"refs/heads/{branch}"):
        raise ContractViolation(f"PR head branchの形式が不正です: {branch!r}")

    commit_records = _pr_commit_records(
        repository=repository,
        base_sha=base_sha,
        head_sha=head_sha,
    )
    commit_messages = [message for _, message in commit_records]
    references_by_commit: list[tuple[str, set[int]]] = []
    for sha, message in commit_records:
        references_by_commit.append((sha, issue_numbers(message, repository)))
    references = {number for _, numbers in references_by_commit for number in numbers}
    if not references or (not is_release_branch(branch) and len(references) != 1):
        raise ContractViolation(
            "PR rangeの参照Issueは同一repositoryのcanonicalなOPEN Issue "
            + ("1件" if not is_release_branch(branch) else "1件以上")
            + "である必要があります: "
            f"件数={len(references)}"
        )
    if not is_release_branch(branch):
        for number in sorted(references):
            _validate_pr_canonical_issue(repository=repository, number=number, issue_loader=issue_loader)
    changed_paths = _pr_changed_paths(repository=repository, base_sha=base_sha, head_sha=head_sha)
    if is_release_branch(branch):
        edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
        tree_cache: dict[str, TreeEntries] = {}
        commit_cache: dict[str, dict[str, object]] = {}
        blob_cache: dict[str, bytes] = {}
        effective = _effective_release_issue_numbers(
            repository=repository,
            references_by_commit=references_by_commit,
            net_paths=changed_paths,
            issue_loader=issue_loader,
            commit_paths=lambda sha: _pr_commit_paths(repository, sha, commit_cache),
            commit_surviving_paths=lambda sha, paths: _pr_surviving_paths_at_head(
                repository, sha, head_sha, paths, edge_cache, tree_cache, commit_cache, blob_cache
            ),
        )
        if not effective:
            raise ContractViolation("release PRにOPEN Issue参照がありません")
    else:
        effective = references
    validate_contract(
        branch=branch,
        default_branch=None,
        repository=repository,
        commit_messages=commit_messages,
        changed_paths=changed_paths,
        issue_loader=issue_loader,
        release_issue_numbers=effective if is_release_branch(branch) else None,
    )
    return effective

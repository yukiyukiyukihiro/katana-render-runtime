from __future__ import annotations

from collections.abc import Callable, Sequence
from push_contract_types import ContractViolation, Issue, IssueLoader, is_release_branch
from push_dependency_fields import dependency_contract_paths
from push_references import issue_numbers
from push_dependency_evidence import dependency_evidence_errors


def validate_contract(
    *,
    branch: str,
    default_branch: str | None,
    repository: str,
    commit_messages: Sequence[str],
    changed_paths: Sequence[str],
    issue_loader: IssueLoader,
    release_issue_numbers: set[int] | None = None,
) -> None:
    if branch == default_branch:
        return

    referenced_numbers: set[int] = set()
    release_branch = is_release_branch(branch)
    if release_branch and release_issue_numbers is not None:
        if any(type(number) is not int or number < 1 for number in release_issue_numbers):
            raise ContractViolation("release Issue集合の形式が不正です")
        referenced_numbers.update(release_issue_numbers)
    else:
        for index, message in enumerate(commit_messages, start=1):
            references = issue_numbers(message, repository)
            if not references and not release_branch:
                raise ContractViolation(
                    f"非default branchのcommit {index}に対象repositoryのIssue参照がありません"
                )
            referenced_numbers.update(references)

    if not referenced_numbers:
        raise ContractViolation(
            "非default branchのcommit範囲に対象repositoryのIssue参照がありません"
        )

    loaded_issues: list[Issue] = []
    for number in sorted(referenced_numbers):
        issue = issue_loader(number)
        if issue is None:
            raise ContractViolation(f"Issue #{number}を対象repositoryで確認できません")
        if issue.state != "OPEN":
            raise ContractViolation(f"Issue #{number}はOPENではありません: {issue.state}")
        loaded_issues.append(issue)

    manifests, lockfiles = dependency_contract_paths(changed_paths)
    if not manifests and not lockfiles:
        return
    issue_errors = [
        dependency_evidence_errors(issue.body, manifests, lockfiles)
        for issue in loaded_issues
    ]
    if any(not errors for errors in issue_errors):
        return
    missing = sorted({error for errors in issue_errors for error in errors})
    raise ContractViolation(
        "参照Issueの依存更新証跡が不足しています: " + ", ".join(missing)
    )


def _effective_release_issue_numbers(
    *,
    repository: str,
    references_by_commit: Sequence[tuple[str, set[int]]],
    net_paths: Sequence[str],
    issue_loader: IssueLoader,
    commit_paths: Callable[[str], Sequence[str]],
    commit_surviving_paths: Callable[[str, Sequence[str]], Sequence[str]],
) -> set[int]:
    """Allow closed refs only when every referencing commit is obsolete in this diff."""
    net_path_set = set(net_paths)
    by_issue: dict[int, list[str]] = {}
    for commit, references in references_by_commit:
        for number in references:
            by_issue.setdefault(number, []).append(commit)
    effective: set[int] = set()
    for number, commits in by_issue.items():
        issue = issue_loader(number)
        if issue is None:
            raise ContractViolation(f"Issue #{number}を対象repositoryで確認できません")
        canonical_url = f"https://github.com/{repository}/issues/{number}"
        if (
            type(issue.number) is not int
            or issue.number != number
            or not isinstance(issue.url, str)
            or issue.url.casefold() != canonical_url.casefold()
        ):
            raise ContractViolation(f"Issue #{number}は対象repositoryのcanonical Issueではありません")
        if issue.state == "OPEN":
            effective.add(number)
            continue
        if issue.state != "CLOSED" or not commits:
            raise ContractViolation(f"Issue #{number}はOPENではありません: {issue.state}")
        for commit in commits:
            paths = tuple(commit_paths(commit))
            if not paths or net_path_set.intersection(paths):
                raise ContractViolation(f"closed Issue #{number}の参照commitが現行差分と重複するか証跡不足です")
            surviving_paths = set(commit_surviving_paths(commit, paths))
            if net_path_set.intersection(surviving_paths):
                raise ContractViolation(
                    f"closed Issue #{number}の参照commit由来の内容がrename先で現行差分に残っています"
                )
    return effective

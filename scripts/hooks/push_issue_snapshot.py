from __future__ import annotations
import push_pr_history

from push_contract_types import ContractViolation, Issue, IssueLoader, _require_repository_name, _require_sha
from push_references import issue_numbers
from push_github import _load_issue


def referenced_issue_snapshot(
    *,
    repository: str,
    base_sha: str,
    head_sha: str,
    issue_loader: IssueLoader | None = None,
) -> tuple[Issue, ...]:
    """Read the complete base..head Issue reference set without PR checkout.

    This deliberately uses the same compare response and reference parser as
    the push contract.  Callers must not substitute GitHub's
    ``closingIssuesReferences``: it omits references that live only in commit
    messages.
    """

    repository = _require_repository_name(repository)
    base_sha = _require_sha(base_sha, "PR base SHA")
    head_sha = _require_sha(head_sha, "PR head SHA")
    if issue_loader is None:
        def load_repository_issue(number: int) -> Issue | None:
            return _load_issue(repository, number)

        issue_loader = load_repository_issue
    references: set[int] = set()
    for message in push_pr_history._pr_commit_messages(
        repository=repository,
        base_sha=base_sha,
        head_sha=head_sha,
    ):
        references.update(issue_numbers(message, repository))

    snapshot: list[Issue] = []
    for number in sorted(references):
        issue = issue_loader(number)
        if issue is None:
            raise ContractViolation(f"Issue #{number}を対象repositoryで確認できません")
        if type(issue.number) is not int or issue.number != number:
            raise ContractViolation(f"Issue #{number}のsnapshot番号が一致しません")
        if (
            not isinstance(issue.state, str)
            or not issue.state
            or not isinstance(issue.body, str)
            or not isinstance(issue.url, str)
        ):
            raise ContractViolation(f"Issue #{number}のsnapshot形式が不正です")
        if not isinstance(issue.updated_at, str) or not issue.updated_at:
            raise ContractViolation(f"Issue #{number}のupdated_atが不正です")
        canonical_url = f"https://github.com/{repository}/issues/{number}"
        if issue.url.casefold() != canonical_url.casefold():
            raise ContractViolation(
                f"Issue #{number}は対象repositoryのcanonical Issue URLではありません"
            )
        snapshot.append(issue)
    return tuple(snapshot)

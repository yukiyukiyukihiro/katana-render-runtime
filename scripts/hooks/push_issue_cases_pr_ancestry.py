from __future__ import annotations
import push_github
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssuePrAncestryTest(PushIssueIssueFixtureBase):
    def test_pr_range_rejects_noncanonical_issue_url(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "status": "ahead",
            "ahead_by": 1,
            "behind_by": 0,
            "total_commits": 1,
            "commits": [
                {"sha": head_sha, "commit": {"message": "fix: linked\n\nRefs #64"}}
            ],
        }
        noncanonical = self.issue(64)
        noncanonical = subject.Issue(
            number=noncanonical.number,
            state=noncanonical.state,
            body=noncanonical.body,
            url="https://github.com/example/other/issues/64",
            updated_at=noncanonical.updated_at,
        )
        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "canonical"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda _number: noncanonical,
                )

    def test_pr_range_rejects_non_integer_canonical_issue_number(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "status": "ahead",
            "ahead_by": 1,
            "behind_by": 0,
            "total_commits": 1,
            "commits": [
                {"sha": head_sha, "commit": {"message": "fix: linked\n\nRefs #64"}}
            ],
        }

        for invalid_number in (True, "64"):
            with self.subTest(invalid_number=invalid_number):
                invalid_issue = subject.Issue(
                    number=invalid_number,  # type: ignore[arg-type]
                    state="OPEN",
                    body="Issue body",
                    url="https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64",
                    updated_at="2026-08-29T03:03:00Z",
                )

                def load_invalid_issue(
                    _number: int,
                    issue: subject.Issue = invalid_issue,
                ) -> subject.Issue:
                    return issue

                with patch.object(push_github, "_gh_json", return_value=compare):
                    with self.assertRaisesRegex(subject.ContractViolation, "snapshot番号"):
                        subject.validate_pr_range(
                            repository="HiroyukiFuruno/katana-render-runtime",
                            pr_number=72,
                            base_sha=base_sha,
                            head_sha=head_sha,
                            branch="fix/issue-contract",
                            issue_loader=load_invalid_issue,
                        )

    def test_referenced_issue_snapshot_uses_complete_base_to_head_commit_references(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "status": "ahead",
            "ahead_by": 2,
            "behind_by": 0,
            "total_commits": 2,
            "commits": [
                {"sha": "c" * 40, "commit": {"message": "feat: first\n\nRefs #64"}},
                {
                    "sha": head_sha,
                    "commit": {
                        "message": "fix: second\n\nRefs https://github.com/HiroyukiFuruno/katana-render-runtime/issues/65"
                    },
                },
            ],
        }
        with patch.object(push_github, "_gh_json", return_value=compare):
            snapshot = subject.referenced_issue_snapshot(
                repository="HiroyukiFuruno/katana-render-runtime",
                base_sha=base_sha,
                head_sha=head_sha,
                issue_loader=lambda number: self.issue(number),
            )
        self.assertEqual([issue.number for issue in snapshot], [64, 65])

    def test_referenced_issue_snapshot_fails_closed_on_missing_updated_at(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "status": "ahead",
            "ahead_by": 1,
            "behind_by": 0,
            "total_commits": 1,
            "commits": [
                {"sha": head_sha, "commit": {"message": "fix: freshness\n\nRefs #64"}}
            ],
        }
        missing_time = subject.Issue(
            64,
            "OPEN",
            "body",
            "https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64",
        )
        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "updated_at"):
                subject.referenced_issue_snapshot(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    base_sha=base_sha,
                    head_sha=head_sha,
                    issue_loader=lambda _number: missing_time,
                )

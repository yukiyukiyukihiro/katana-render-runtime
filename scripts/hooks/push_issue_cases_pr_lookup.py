from __future__ import annotations
import push_github
import push_pr_history
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssuePrLookupTest(PushIssueIssueFixtureBase):
    def test_referenced_issue_snapshot_rejects_noncanonical_or_noninteger_issue(self) -> None:
        repository = "HiroyukiFuruno/katana-render-runtime"
        base_sha = "a" * 40
        head_sha = "b" * 40
        cases = (
            subject.Issue(
                True,
                "OPEN",
                "body",
                f"https://github.com/{repository}/issues/64",
                "2026-08-29T03:03:00Z",
            ),
            subject.Issue(
                64,
                "OPEN",
                "body",
                "https://github.com/example/other/issues/64",
                "2026-08-29T03:03:00Z",
            ),
        )
        with patch.object(
            push_pr_history,
            "_pr_commit_messages",
            return_value=["fix: canonical snapshot\n\nRefs #64"],
        ):
            for invalid_issue in cases:
                with self.subTest(issue=invalid_issue):
                    def load_invalid_issue(
                        _number: int,
                        issue: subject.Issue = invalid_issue,
                    ) -> subject.Issue:
                        return issue

                    with self.assertRaisesRegex(subject.ContractViolation, "snapshot番号|canonical"):
                        subject.referenced_issue_snapshot(
                            repository=repository,
                            base_sha=base_sha,
                            head_sha=head_sha,
                            issue_loader=load_invalid_issue,
                        )

    def test_pr_range_fails_closed_when_compare_commits_are_truncated(self) -> None:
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
                {"sha": head_sha, "commit": {"message": "feat: only one\n\nRefs #64"}}
            ],
        }

        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "全commit"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number),
                )

    def test_pr_range_fails_when_any_base_to_head_commit_lacks_an_issue(self) -> None:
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
                {
                    "sha": "c" * 40,
                    "commit": {"message": "feat: linked\n\nRefs #64"},
                },
                {"sha": head_sha, "commit": {"message": "fix: unlinked"}},
            ],
            "files": [{"filename": "scripts/hooks/pre-push.sh"}],
        }

        def gh_json(*arguments: str) -> object:
            return compare

        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            with self.assertRaisesRegex(subject.ContractViolation, "Issue参照"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number),
                )

    def test_pr_range_allows_a_base_advanced_after_branch_diverged(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        merge_base_sha = "c" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": merge_base_sha},
            "status": "diverged",
            "ahead_by": 1,
            "behind_by": 2,
            "total_commits": 1,
            "commits": [
                {"sha": head_sha, "commit": {"message": "fix: contract\n\nRefs #64"}}
            ],
            "files": [{"filename": "scripts/hooks/pre-push.sh"}],
        }

        def gh_json(*arguments: str) -> object:
            return compare

        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            self.assertEqual(
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number),
                ),
                {64},
            )

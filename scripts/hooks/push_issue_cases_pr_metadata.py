from __future__ import annotations
import push_github
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssuePrMetadataTest(PushIssueIssueFixtureBase):
    def test_pr_range_rejects_zero_referenced_issues(self) -> None:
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
                {"sha": head_sha, "commit": {"message": "fix: unlinked"}}
            ],
        }
        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "1件"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number),
                )

    def test_pr_range_rejects_multiple_referenced_issues(self) -> None:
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
                {
                    "sha": head_sha,
                    "commit": {"message": "fix: linked\n\nRefs #64 #65"},
                }
            ],
        }
        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "1件"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number),
                )

    def test_release_pr_range_accepts_multiple_open_canonical_issues(self) -> None:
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
                {"sha": "c" * 40, "commit": {"message": "release: v0.4.22\n\nRefs #64 #65"}},
                {"sha": head_sha, "commit": {"message": "fix: review feedback"}},
            ],
            "files": [{"filename": "scripts/hooks/pre-push.sh"}],
        }
        issues = {64: self.issue(64), 65: self.issue(65)}
        with patch.object(push_github, "_gh_json", return_value=compare):
            self.assertEqual(
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=99,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="release/v0.4.22",
                    issue_loader=issues.get,
                ),
                {64, 65},
            )

    def test_pr_range_rejects_closed_release_issue(self) -> None:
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
                {
                    "sha": head_sha,
                    "commit": {"message": "release: v0.4.21\n\nRefs #64"},
                }
            ],
            "files": [{"filename": "Cargo.lock"}],
        }
        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "provenance commit SHA"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=87,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="release/v0.4.21",
                    issue_loader=lambda number: self.issue(number, state="CLOSED"),
                )

    def test_pr_range_rejects_closed_issue_outside_release_branch(self) -> None:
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
            "files": [{"filename": "scripts/hooks/pre-push.sh"}],
        }
        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "OPEN"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=87,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number, state="CLOSED"),
                )

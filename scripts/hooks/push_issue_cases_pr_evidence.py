from __future__ import annotations
import push_git
import push_github
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssuePrEvidenceTest(PushIssueIssueFixtureBase):
    def test_pr_range_validates_github_metadata_without_git_or_pr_checkout(self) -> None:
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
                {"sha": head_sha, "commit": {"message": "feat: contract\n\nRefs #64"}}
            ],
            "files": [{"filename": "scripts/hooks/pre-push.sh"}],
        }

        def gh_json(*arguments: str) -> object:
            if arguments == (
                f"repos/HiroyukiFuruno/katana-render-runtime/compare/{base_sha}...{head_sha}",
            ):
                return compare
            raise AssertionError(f"unexpected GitHub API request: {arguments}")

        with patch.object(push_github, "_gh_json", side_effect=gh_json), patch.object(
            push_git,
            "_run_git",
            side_effect=AssertionError("PR range mode must not invoke git or check out PR code"),
        ):
            references = subject.validate_pr_range(
                repository="HiroyukiFuruno/katana-render-runtime",
                pr_number=72,
                base_sha=base_sha,
                head_sha=head_sha,
                branch="fix/issue-contract",
                issue_loader=lambda number: self.issue(number),
            )

        self.assertEqual(references, {64})

    def test_pr_range_binds_changed_paths_to_the_same_immutable_base_and_head(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        comparison = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "status": "ahead",
            "ahead_by": 1,
            "behind_by": 0,
            "total_commits": 1,
            "commits": [
                {"sha": head_sha, "commit": {"message": "fix: contract\n\nRefs #64"}}
            ],
            "files": [{"filename": "scripts/hooks/pre-push.sh"}],
        }
        calls: list[tuple[str, ...]] = []

        def gh_json(*arguments: str) -> object:
            calls.append(arguments)
            self.assertEqual(
                arguments,
                (f"repos/HiroyukiFuruno/katana-render-runtime/compare/{base_sha}...{head_sha}",),
            )
            return comparison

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
        self.assertEqual(len(calls), 2)

    def test_release_pr_range_accepts_obsolete_closed_reference_with_open_issue(self) -> None:
        repository = "HiroyukiFuruno/katana-render-runtime"
        base_sha, obsolete_sha, head_sha = "a" * 40, "c" * 40, "b" * 40
        main_compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "status": "ahead",
            "ahead_by": 2,
            "behind_by": 0,
            "total_commits": 2,
            "commits": [
                {"sha": obsolete_sha, "commit": {"message": "old change\n\nRefs #64"}},
                {"sha": head_sha, "commit": {"message": "current change\n\nRefs #65"}},
            ],
            "files": [{"filename": "src/active.rs"}],
        }
        historical_compare = {
            "base_commit": {"sha": base_sha},
            "files": [{"filename": "old/obsolete.yml"}],
        }
        rename_compare = {
            "base_commit": {"sha": obsolete_sha},
            "total_commits": 1,
            "ahead_by": 1,
            "commits": [{"sha": head_sha}],
            "files": [
                {"filename": "old/obsolete.yml", "status": "removed"},
                {"filename": "src/active.rs", "status": "modified"},
            ],
        }

        def gh_json(*arguments: str) -> object:
            endpoint = arguments[0]
            if endpoint == f"repos/{repository}/compare/{base_sha}...{head_sha}":
                return main_compare
            if endpoint == f"repos/{repository}/git/commits/{obsolete_sha}":
                return {"sha": obsolete_sha, "parents": [{"sha": base_sha}]}
            if endpoint == f"repos/{repository}/compare/{base_sha}...{obsolete_sha}":
                return historical_compare
            if endpoint == f"repos/{repository}/compare/{obsolete_sha}...{head_sha}":
                return rename_compare
            if endpoint == f"repos/{repository}/git/commits/{head_sha}":
                return {"sha": head_sha, "parents": [{"sha": obsolete_sha}]}
            raise AssertionError(f"unexpected GitHub API request: {arguments}")

        def issue_loader(number: int) -> subject.Issue:
            return self.issue(number, state="CLOSED" if number == 64 else "OPEN")

        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            references = subject.validate_pr_range(
                repository=repository,
                pr_number=99,
                base_sha=base_sha,
                head_sha=head_sha,
                branch="release/v0.4.22",
                issue_loader=issue_loader,
            )
        self.assertEqual(references, {65})

from __future__ import annotations
import push_github
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssuePrDiffTest(PushIssueIssueFixtureBase):
    def test_pr_range_fails_when_compare_final_commit_is_not_head(self) -> None:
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
                {"sha": "c" * 40, "commit": {"message": "fix: contract\n\nRefs #64"}}
            ],
        }

        with patch.object(push_github, "_gh_json", return_value=compare):
            with self.assertRaisesRegex(subject.ContractViolation, "最終commit"):
                subject.validate_pr_range(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    pr_number=72,
                    base_sha=base_sha,
                    head_sha=head_sha,
                    branch="fix/issue-contract",
                    issue_loader=lambda number: self.issue(number),
                )

    def test_pr_changed_paths_uses_complete_commit_trees_at_github_compare_files_limit(self) -> None:
        base_sha, merge_base_sha, head_sha = "a" * 40, "b" * 40, "c" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": merge_base_sha},
            "files": [{"filename": f"fixtures/{entry}.txt"} for entry in range(300)],
        }
        merge_base_tree_sha, head_tree_sha = "d" * 40, "e" * 40
        merge_base_entries = [
            {"path": f"fixtures/{entry}.txt", "mode": "100644", "type": "blob", "sha": "e" * 40}
            for entry in range(301)
        ]
        head_entries = [*merge_base_entries]
        head_entries[0] = {**head_entries[0], "sha": "f" * 40}
        head_entries.append(
            {
                "path": ".github/workflows/new.yml",
                "mode": "100644",
                "type": "blob",
                "sha": "1" * 40,
            }
        )

        def gh_json(*arguments: str) -> object:
            endpoint = arguments[0]
            if "/compare/" in endpoint:
                return compare
            if f"/git/commits/{merge_base_sha}" in endpoint:
                return {"sha": merge_base_sha, "tree": {"sha": merge_base_tree_sha}}
            if f"/git/commits/{head_sha}" in endpoint:
                return {"sha": head_sha, "tree": {"sha": head_tree_sha}}
            if f"/git/trees/{merge_base_tree_sha}?recursive=1" in endpoint:
                return {"sha": merge_base_tree_sha, "truncated": False, "tree": merge_base_entries}
            if f"/git/trees/{head_tree_sha}?recursive=1" in endpoint:
                return {"sha": head_tree_sha, "truncated": False, "tree": head_entries}
            raise AssertionError(endpoint)

        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            self.assertEqual(
                subject._pr_changed_paths(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    base_sha=base_sha,
                    head_sha=head_sha,
                ),
                [".github/workflows/new.yml", "fixtures/0.txt"],
            )

    def test_pr_changed_paths_fails_closed_when_fallback_tree_is_truncated(self) -> None:
        base_sha, head_sha = "a" * 40, "b" * 40
        base_tree_sha = "c" * 40
        compare = {
            "base_commit": {"sha": base_sha},
            "merge_base_commit": {"sha": base_sha},
            "files": [{"filename": f"fixtures/{entry}.txt"} for entry in range(300)],
        }

        def gh_json(*arguments: str) -> object:
            endpoint = arguments[0]
            if "/compare/" in endpoint:
                return compare
            if f"/git/commits/{base_sha}" in endpoint:
                return {"sha": base_sha, "tree": {"sha": base_tree_sha}}
            if f"/git/trees/{base_tree_sha}?recursive=1" in endpoint:
                return {"truncated": True, "tree": []}
            raise AssertionError(endpoint)

        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            with self.assertRaisesRegex(subject.ContractViolation, "打ち切られた"):
                subject._pr_changed_paths(
                    repository="HiroyukiFuruno/katana-render-runtime",
                    base_sha=base_sha,
                    head_sha=head_sha,
                )

    def test_new_branch_without_upstream_uses_origin(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(
                ["git", "init", "--initial-branch=master"],
                cwd=repository,
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                [
                    "git",
                    "remote",
                    "add",
                    "origin",
                    "https://github.com/HiroyukiFuruno/katana-render-runtime.git",
                ],
                cwd=repository,
                check=True,
            )
            self.assertEqual(subject.branch_remote(repository, "feature/new"), "origin")

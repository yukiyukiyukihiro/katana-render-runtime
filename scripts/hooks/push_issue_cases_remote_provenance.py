from __future__ import annotations
import push_github
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueRemoteProvenanceTest(PushIssueIssueFixtureBase):
    def test_remote_commit_rename_provenance_rejects_current_net_path(self) -> None:
        repository = "HiroyukiFuruno/katana-render-runtime"
        issue_commit, head = "c" * 40, "d" * 40
        compare = {
            "base_commit": {"sha": issue_commit},
            "total_commits": 1,
            "ahead_by": 1,
            "commits": [{"sha": head}],
            "files": [{
                "filename": "new/name.rs",
                "previous_filename": "old/name.rs",
                "status": "renamed",
            }],
        }
        commit = {"sha": head, "parents": [{"sha": issue_commit}]}

        def gh_json(*arguments: str) -> object:
            if arguments[0] == f"repos/{repository}/git/commits/{head}":
                return commit
            if arguments[0] == f"repos/{repository}/compare/{issue_commit}...{head}":
                return compare
            raise AssertionError(f"unexpected GitHub API request: {arguments}")

        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            surviving_paths = subject._pr_surviving_paths_at_head(
                repository,
                issue_commit,
                head,
                ["old/name.rs"],
                {},
            )
        self.assertEqual(surviving_paths, ["new/name.rs"])
        self.assert_renamed_closed_reference_rejected(
            issue_commit=issue_commit,
            net_paths=["new/name.rs"],
            commit_paths=lambda _sha: ["old/name.rs"],
            commit_surviving_paths=lambda _sha, _paths: surviving_paths,
        )

    def test_remote_rename_provenance_traces_both_merge_parents_and_later_edits(self) -> None:
        repository = "HiroyukiFuruno/katana-render-runtime"
        source, mainline, rename_side, merge, head = (
            character * 40 for character in ("1", "2", "3", "4", "5")
        )
        compare_range = {
            "base_commit": {"sha": source},
            "total_commits": 4,
            "ahead_by": 4,
            "commits": [{"sha": sha} for sha in (mainline, rename_side, merge, head)],
        }
        commits = {
            mainline: {"sha": mainline, "parents": [{"sha": source}]},
            rename_side: {"sha": rename_side, "parents": [{"sha": source}]},
            merge: {"sha": merge, "parents": [{"sha": mainline}, {"sha": rename_side}]},
            head: {"sha": head, "parents": [{"sha": merge}]},
        }
        edge_files = {
            (source, mainline): [],
            (source, rename_side): [{
                "filename": "new/name.rs",
                "previous_filename": "old/name.rs",
                "status": "renamed",
            }],
            (mainline, merge): [{
                "filename": "new/name.rs",
                "previous_filename": "old/name.rs",
                "status": "renamed",
            }],
            (rename_side, merge): [],
            (merge, head): [{"filename": "new/name.rs", "status": "modified"}],
        }
        calls: list[str] = []

        def gh_json(*arguments: str) -> object:
            endpoint = arguments[0]
            calls.append(endpoint)
            if endpoint == f"repos/{repository}/compare/{source}...{head}":
                return compare_range
            for commit_sha, payload in commits.items():
                if endpoint == f"repos/{repository}/git/commits/{commit_sha}":
                    return payload
            for (parent_sha, commit_sha), files in edge_files.items():
                if endpoint == f"repos/{repository}/compare/{parent_sha}...{commit_sha}":
                    return {"base_commit": {"sha": parent_sha}, "files": files}
            raise AssertionError(f"unexpected GitHub API request: {arguments}")

        edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            self.assert_renamed_closed_reference_rejected(
                issue_commit=source,
                net_paths=["new/name.rs"],
                commit_paths=lambda _sha: ["old/name.rs"],
                commit_surviving_paths=lambda sha, paths: subject._pr_surviving_paths_at_head(
                    repository, sha, head, paths, edge_cache
                ),
            )
        self.assertIn((merge, head), edge_cache)
        self.assertEqual(len(edge_cache), len(edge_files))

    def test_remote_same_commit_heavy_move_rewrite_fails_closed(self) -> None:
        repository = "HiroyukiFuruno/katana-render-runtime"
        source, head = "6" * 40, "7" * 40
        compare = {
            "base_commit": {"sha": source},
            "total_commits": 1,
            "ahead_by": 1,
            "commits": [{"sha": head}],
            "files": [
                {"filename": "old/name.rs", "status": "removed"},
                {"filename": "new/name.rs", "status": "added"},
            ],
        }
        commit = {"sha": head, "parents": [{"sha": source}]}

        def gh_json(*arguments: str) -> object:
            endpoint = arguments[0]
            if endpoint == f"repos/{repository}/git/commits/{head}":
                return commit
            if endpoint == f"repos/{repository}/compare/{source}...{head}":
                return compare
            raise AssertionError(f"unexpected GitHub API request: {arguments}")

        edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
        with patch.object(push_github, "_gh_json", side_effect=gh_json):
            with self.assertRaisesRegex(subject.ContractViolation, "削除と同一edgeの追加"):
                subject._effective_release_issue_numbers(
                    repository=repository,
                    references_by_commit=[(source, {64})],
                    net_paths=["new/name.rs"],
                    issue_loader=lambda number: self.issue(number, state="CLOSED"),
                    commit_paths=lambda _sha: ["old/name.rs"],
                    commit_surviving_paths=lambda sha, paths: subject._pr_surviving_paths_at_head(
                        repository, sha, head, paths, edge_cache
                    ),
                )

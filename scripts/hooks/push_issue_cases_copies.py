from __future__ import annotations
import push_github
import tempfile
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueCopiesTest(PushIssueIssueFixtureBase):
    def test_remote_added_copy_then_source_deletion_retains_closed_provenance(self) -> None:
        self.assert_added_copy_then_source_deletion_retains_closed_provenance(edited_copy=False)

    def test_remote_edited_copy_then_source_deletion_matches_native_git_provenance(self) -> None:
        self.assert_added_copy_then_source_deletion_retains_closed_provenance(edited_copy=True)

    def test_merge_independent_addition_and_retired_paths_have_local_remote_parity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            git = self.local_fixture_git(repository)
            source = self.prepare_local_history_repository(
                repository,
                initial_branch="main",
                baseline_files=(
                    ("old.rs", "retired closed issue implementation\n"),
                    ("README.md", "baseline\n"),
                ),
            )
            git("switch", "-qc", "retired")
            git("rm", "old.rs")
            git("commit", "-qm", "retire source")
            retired = git("rev-parse", "HEAD")
            (repository / "drawio.br").write_text("unrelated compressed drawio asset\n", encoding="utf-8")
            for index in range(300):
                (repository / f"drawio-asset-{index}.txt").write_text(f"drawio asset {index}\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "add independent asset")
            added = git("rev-parse", "HEAD")
            git("switch", "main")
            (repository / "README.md").write_text("mainline update\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "mainline")
            mainline = git("rev-parse", "HEAD")
            git("merge", "--no-ff", "-qm", "merge independent asset and retirement", "retired")
            head = git("rev-parse", "HEAD")
            records = subject._local_path_edge_records(repository, mainline, head, {})
            self.assertIn(("D", ("old.rs",)), records)
            self.assertIn(("A", ("drawio.br",)), records)
            self.assertGreaterEqual(len(records), 300)
            local_edges: dict[
                tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]
            ] = {}
            local = subject._local_surviving_paths_at_head(repository, source, head, ["old.rs"], local_edges)
            self.assertEqual(local, [])
            self.assertNotIn((retired, added), local_edges)
            remote_edges: dict[
                tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]
            ] = {}
            calls: list[str] = []
            with patch.object(push_github, "_gh_json", side_effect=self.remote_git_history(repository, calls)):
                remote = subject._pr_surviving_paths_at_head("owner/repo", source, head, ["old.rs"], remote_edges)
            self.assertEqual(remote, local)
            self.assertNotIn((retired, added), remote_edges)
            self.assertIn(f"repos/owner/repo/git/commits/{added}", calls)
            tree_calls = [endpoint for endpoint in calls if "/git/trees/" in endpoint]
            self.assertEqual(len(tree_calls), len(set(tree_calls)))

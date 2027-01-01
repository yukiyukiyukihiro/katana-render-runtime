from __future__ import annotations
import subprocess
import tempfile
from pathlib import Path
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueCommitPathsTest(PushIssueIssueFixtureBase):
    def test_local_commit_path_proof_uses_real_git_history(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            old_path = repository / "old" / "obsolete.yml"
            self.prepare_local_history_repository(
                repository,
                baseline_files=(("old/obsolete.yml", "baseline\n"),),
            )
            old_path.write_text("obsolete change\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "old governance\n\nRefs #64"], cwd=repository, check=True)
            commit = subject._run_git(repository, "rev-parse", "HEAD")
            self.assertEqual(subject._local_commit_paths(repository, commit), ["old/obsolete.yml"])
            (repository / "src").mkdir()
            (repository / "src" / "active.rs").write_text("active\n", encoding="utf-8")
            old_path.write_text("baseline\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "active change\n\nRefs #65"], cwd=repository, check=True)
            net_paths = subject.parse_name_status_paths(
                subject._run_git(repository, "diff", "--name-status", "-z", "--find-renames", "HEAD~2...HEAD")
            )
            active_commit = subject._run_git(repository, "rev-parse", "HEAD")
            edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
            result = subject._effective_release_issue_numbers(
                repository="HiroyukiFuruno/katana-render-runtime",
                references_by_commit=[(commit, {64}), (active_commit, {65})],
                net_paths=net_paths,
                issue_loader=lambda number: self.issue(number, state="CLOSED" if number == 64 else "OPEN"),
                commit_paths=lambda sha: subject._local_commit_paths(repository, sha),
                commit_surviving_paths=lambda sha, paths: subject._local_surviving_paths_at_head(
                    repository, sha, active_commit, paths, edge_cache
                ),
            )
            self.assertEqual(result, {65})

    def test_replace_ref_cannot_hide_closed_issue_provenance_or_ancestor_range(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            baseline = self.prepare_local_history_repository(
                repository,
                initial_branch="main",
            )

            obsolete_path = repository / "old" / "closed-issue.rs"
            obsolete_path.parent.mkdir()
            obsolete_path.write_text("closed issue source\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "closed issue source\n\nRefs #64"], cwd=repository, check=True)
            issue_commit = subject._run_git(repository, "rev-parse", "HEAD")

            subprocess.run(["git", "switch", "-qc", "replacement", baseline], cwd=repository, check=True)
            (repository / "foreign.txt").write_text("replacement object\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "unrelated replacement"], cwd=repository, check=True)
            replacement_commit = subject._run_git(repository, "rev-parse", "HEAD")

            subprocess.run(["git", "switch", "main"], cwd=repository, check=True, capture_output=True)
            (repository / "src").mkdir()
            (repository / "src" / "active.rs").write_text("active change\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "active change"], cwd=repository, check=True)
            head = subject._run_git(repository, "rev-parse", "HEAD")
            subprocess.run(["git", "replace", issue_commit, replacement_commit], cwd=repository, check=True)

            self.assertEqual(subject._local_commit_paths(repository, issue_commit), ["old/closed-issue.rs"])
            self.assertTrue(subject._is_ancestor(repository, issue_commit, head))
            with self.assertRaisesRegex(subject.ContractViolation, "ancestorではありません"):
                subject._local_surviving_paths_at_head(
                    repository, replacement_commit, head, ["foreign.txt"], {}
                )

    def test_closed_reference_rejects_issue_content_renamed_to_current_net_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            baseline = self.prepare_local_history_repository(repository)
            old_path = repository / "old" / "name.rs"
            old_path.parent.mkdir()
            old_path.write_text("surviving issue content\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "add old source\n\nRefs #64"], cwd=repository, check=True)
            issue_commit = subject._run_git(repository, "rev-parse", "HEAD")
            new_path = repository / "new" / "name.rs"
            new_path.parent.mkdir()
            old_path.rename(new_path)
            subprocess.run(["git", "add", "-A"], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "move source"], cwd=repository, check=True)
            new_path.write_text("surviving issue content\n" + ("edited line\n" * 30), encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "edit moved source"], cwd=repository, check=True)
            head = subject._run_git(repository, "rev-parse", "HEAD")
            net_paths = subject.parse_name_status_paths(
                subject._run_git(
                    repository,
                    "diff",
                    "--name-status",
                    "-z",
                    "--find-renames",
                    baseline,
                    head,
                )
            )
            self.assertEqual(net_paths, ["new/name.rs"])
            self.assertEqual(subject._local_commit_paths(repository, issue_commit), ["old/name.rs"])
            edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
            surviving_paths = subject._local_surviving_paths_at_head(
                repository, issue_commit, head, ["old/name.rs"], edge_cache
            )
            self.assertEqual(surviving_paths, ["new/name.rs"])
            self.assert_renamed_closed_reference_rejected(
                issue_commit=issue_commit,
                net_paths=net_paths,
                commit_paths=lambda sha: subject._local_commit_paths(repository, sha),
                commit_surviving_paths=lambda sha, paths: subject._local_surviving_paths_at_head(
                    repository, sha, head, paths, edge_cache
                ),
            )

from __future__ import annotations
import subprocess
import tempfile
from pathlib import Path
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueRenamePathsTest(PushIssueIssueFixtureBase):
    def test_local_second_parent_rename_survives_merge_and_remains_active(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            baseline = self.prepare_local_history_repository(
                repository,
                initial_branch="main",
            )
            old_path = repository / "old" / "name.rs"
            old_path.parent.mkdir()
            old_path.write_text("surviving issue content\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "add source\n\nRefs #64"], cwd=repository, check=True)
            issue_commit = subject._run_git(repository, "rev-parse", "HEAD")
            subprocess.run(["git", "switch", "-qc", "rename-side"], cwd=repository, check=True)
            new_path = repository / "new" / "name.rs"
            new_path.parent.mkdir()
            old_path.rename(new_path)
            subprocess.run(["git", "add", "-A"], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "rename on second parent"], cwd=repository, check=True)
            rename_commit = subject._run_git(repository, "rev-parse", "HEAD")
            subprocess.run(["git", "switch", "main"], cwd=repository, check=True, capture_output=True)
            (repository / "README.md").write_text("mainline update\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "mainline update"], cwd=repository, check=True)
            subprocess.run(
                ["git", "merge", "--no-ff", "-qm", "merge rename side", "rename-side"],
                cwd=repository,
                check=True,
            )
            head = subject._run_git(repository, "rev-parse", "HEAD")
            parents = subject._run_git(repository, "rev-list", "--parents", "-n", "1", head).split()
            self.assertEqual(len(parents), 3)
            self.assertEqual(parents[2], rename_commit)
            net_paths = subject.parse_name_status_paths(
                subject._run_git(repository, "diff", "--name-status", "-z", "--find-renames", baseline, head)
            )
            self.assertEqual(net_paths, ["README.md", "new/name.rs"])
            edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
            surviving = subject._local_surviving_paths_at_head(
                repository, issue_commit, head, ["old/name.rs"], edge_cache
            )
            self.assertEqual(surviving, ["new/name.rs"])
            self.assertNotEqual(issue_commit, rename_commit)

    def test_local_renamed_closed_reference_is_obsolete_after_surviving_path_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            baseline = self.prepare_local_history_repository(
                repository,
                baseline_files=(
                    ("README.md", "baseline\n"),
                    ("src/active.rs", "baseline active\n"),
                ),
            )
            old_path = repository / "old" / "name.rs"
            old_path.parent.mkdir()
            old_path.write_text("obsolete governance content\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "add obsolete source\n\nRefs #64"], cwd=repository, check=True)
            issue_commit = subject._run_git(repository, "rev-parse", "HEAD")
            new_path = repository / "new" / "name.rs"
            new_path.parent.mkdir()
            old_path.rename(new_path)
            subprocess.run(["git", "add", "-A"], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "rename source"], cwd=repository, check=True)
            new_path.unlink()
            (repository / "src" / "active.rs").write_text("current active\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "delete obsolete source\n\nRefs #65"], cwd=repository, check=True)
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
            self.assertEqual(net_paths, ["src/active.rs"])
            edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
            result = self.effective_issues_for_closed_reference(
                issue_commit=issue_commit,
                net_paths=net_paths,
                commit_paths=lambda sha: subject._local_commit_paths(repository, sha),
                commit_surviving_paths=lambda sha, paths: subject._local_surviving_paths_at_head(
                    repository, sha, head, paths, edge_cache
                ),
            )
            self.assertEqual(result, set())

    def test_local_same_commit_heavy_move_rewrite_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            baseline = self.prepare_local_history_repository(repository)
            old_path = repository / "old" / "name.rs"
            old_path.parent.mkdir()
            old_path.write_text("".join(f"old unique line {index}\n" for index in range(20)), encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "add source\n\nRefs #64"], cwd=repository, check=True)
            issue_commit = subject._run_git(repository, "rev-parse", "HEAD")
            old_path.unlink()
            new_path = repository / "new" / "name.rs"
            new_path.parent.mkdir()
            new_path.write_text("".join(f"new unrelated rewrite {index}\n" for index in range(60)), encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=repository, check=True)
            subprocess.run(["git", "commit", "-qm", "move and rewrite in one commit"], cwd=repository, check=True)
            head = subject._run_git(repository, "rev-parse", "HEAD")
            net_paths = subject.parse_name_status_paths(
                subject._run_git(repository, "diff", "--name-status", "-z", "--find-renames", baseline, head)
            )
            self.assertEqual(net_paths, ["new/name.rs"])
            edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
            self.assertEqual(
                set(subject._local_path_edge_records(repository, issue_commit, head, edge_cache)),
                {("D", ("old/name.rs",)), ("A", ("new/name.rs",))},
            )
            with self.assertRaisesRegex(subject.ContractViolation, "削除と同一edgeの追加"):
                self.effective_issues_for_closed_reference(
                    issue_commit=issue_commit,
                    net_paths=net_paths,
                    commit_paths=lambda sha: subject._local_commit_paths(repository, sha),
                    commit_surviving_paths=lambda sha, paths: subject._local_surviving_paths_at_head(
                        repository, sha, head, paths, edge_cache
                    ),
                )

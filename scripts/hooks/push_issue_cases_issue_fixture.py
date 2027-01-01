from __future__ import annotations
import push_github
import base64
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_cli_fixture import PushIssueCliFixtureBase


class PushIssueIssueFixtureBase(PushIssueCliFixtureBase):
    def validate(
        self,
        *,
        branch: str = "feature/contract",
        messages: list[str] | None = None,
        changed_paths: list[str] | None = None,
        issue: subject.Issue | None = None,
    ) -> None:
        selected_issue = issue or self.issue()
        subject.validate_contract(
            branch=branch,
            default_branch="master",
            repository="HiroyukiFuruno/katana-render-runtime",
            commit_messages=messages or ["feat: add contract\n\nRefs #64"],
            changed_paths=changed_paths or ["scripts/hooks/pre-push.sh"],
            issue_loader=lambda number: selected_issue
            if number == selected_issue.number
            else None,
        )

    @staticmethod
    def remote_git_history(
        repository: Path,
        calls: list[str],
    ) -> Callable[[str], object]:
        """実Gitのimmutable objectをGitHubのcommit/tree/compare形式で返す。"""
        def gh_json(endpoint: str) -> object:
            calls.append(endpoint)
            if "/git/commits/" in endpoint:
                sha = endpoint.rsplit("/", 1)[1]
                parents = subject._run_git(repository, "rev-list", "--parents", "-n", "1", sha).split()[1:]
                tree = subject._run_git(repository, "rev-parse", f"{sha}^{{tree}}")
                return {"sha": sha, "parents": [{"sha": parent} for parent in parents], "tree": {"sha": tree}}
            if "/git/trees/" in endpoint:
                tree = endpoint.rsplit("/", 1)[1].split("?", 1)[0]
                entries = []
                for record in subject._run_git(repository, "ls-tree", "-rz", tree).split("\x00"):
                    if record:
                        metadata, path = record.split("\t", 1)
                        mode, entry_type, sha = metadata.split()
                        entries.append({"path": path, "mode": mode, "type": entry_type, "sha": sha})
                return {"sha": tree, "truncated": False, "tree": entries}
            if "/git/blobs/" in endpoint:
                sha = endpoint.rsplit("/", 1)[1]
                data = subprocess.check_output(["git", "cat-file", "blob", sha], cwd=repository)
                return {"sha": sha, "size": len(data), "encoding": "base64", "content": base64.b64encode(data).decode()}
            if "/compare/" in endpoint:
                base, head = endpoint.rsplit("/", 1)[1].split("...")
                commits = subject._run_git(repository, "rev-list", "--reverse", "--topo-order", f"{base}..{head}").splitlines()
                files = []
                for kind, paths in subject._local_path_edge_records(repository, base, head, {}):
                    status = {"A": "added", "C": "added", "D": "removed", "M": "modified", "R": "renamed"}[kind]
                    entry = {"filename": paths[-1], "status": status}
                    if kind == "R":
                        entry["previous_filename"] = paths[0]
                    files.append(entry)
                return {"base_commit": {"sha": base}, "total_commits": len(commits), "ahead_by": len(commits), "commits": [{"sha": sha} for sha in commits], "files": files}
            raise AssertionError(f"unexpected GitHub API request: {endpoint}")
        return gh_json

    def assert_added_copy_then_source_deletion_retains_closed_provenance(self, *, edited_copy: bool) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            git = self.local_fixture_git(repository)
            original = "".join(f"closed issue implementation line {index}\n" for index in range(100))
            source = self.prepare_local_history_repository(
                repository,
                initial_branch="main",
                baseline_files=(("old.rs", original),),
            )
            shutil.copyfile(repository / "old.rs", repository / "copied.rs")
            (repository / "copied.rs").chmod(0o755)
            if edited_copy:
                (repository / "copied.rs").write_text(original.replace("line 99\n", "edited last line\n"), encoding="utf-8")
            for index in range(299):
                (repository / f"asset-{index}.txt").write_text(f"independent asset {index}\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "copy")
            copied = git("rev-parse", "HEAD")
            self.assertIn(("C", ("old.rs", "copied.rs")), subject._local_path_edge_records(repository, source, copied, {}))
            git("rm", "old.rs")
            git("commit", "-qm", "delete original")
            head = git("rev-parse", "HEAD")
            local = subject._local_surviving_paths_at_head(repository, source, head, ["old.rs"], {})
            calls: list[str] = []
            with patch.object(push_github, "_gh_json", side_effect=self.remote_git_history(repository, calls)):
                remote = subject._pr_surviving_paths_at_head("owner/repo", source, head, ["old.rs"], {})
            self.assertEqual(local, ["copied.rs"])
            self.assertEqual(remote, local)
            self.assert_renamed_closed_reference_rejected(
                issue_commit=source,
                net_paths=["copied.rs"],
                commit_paths=lambda _sha: ["old.rs"],
                commit_surviving_paths=lambda _sha, _paths: remote,
            )

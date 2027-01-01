from __future__ import annotations
import push_git
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueFastForwardTest(PushIssueIssueFixtureBase):
    def test_pushed_branch_updates_keeps_multiple_branches_and_skips_delete_default_and_tag(
        self,
    ) -> None:
        updates = subject.pushed_branch_updates(
            (
                ("refs/heads/feature-a", "a" * 40, "refs/heads/feature-a", "0" * 40),
                ("refs/heads/feature-b", "b" * 40, "refs/heads/feature-b", "0" * 40),
                ("refs/heads/master", "c" * 40, "refs/heads/master", "0" * 40),
                ("refs/heads/deleted", "0" * 40, "refs/heads/deleted", "d" * 40),
                ("refs/tags/v1", "e" * 40, "refs/tags/v1", "0" * 40),
                ("refs/heads/feature-a", "a" * 40, "refs/heads/feature-a", "0" * 40),
            ),
            default_branch="master",
        )
        self.assertEqual(updates, (("feature-a", "a" * 40), ("feature-b", "b" * 40)))

    def test_fast_forward_push_checks_only_the_new_remote_to_local_range(self) -> None:
        repository = Path("/tmp/verify-push-range")
        remote_sha = "a" * 40
        local_sha = "b" * 40
        with patch.object(push_git, "_is_ancestor", side_effect=(True, False)) as ancestor:
            self.assertEqual(
                subject.push_validation_range_base(
                    repository,
                    remote_sha=remote_sha,
                    local_sha=local_sha,
                    default_range_base="origin/master",
                ),
                remote_sha,
            )
        self.assertEqual(
            ancestor.call_args_list,
            [
                ((repository, remote_sha, local_sha), {}),
                ((repository, "origin/master", local_sha), {}),
            ],
        )

    def test_fast_forward_push_after_merging_live_default_excludes_default_commits(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            def git(*arguments: str) -> str:
                return subprocess.run(
                    ["git", *arguments],
                    cwd=repository,
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip()

            git("init", "--initial-branch=master")
            git("config", "user.name", "Issue Contract Test")
            git("config", "user.email", "issue@example.com")
            (repository / "base.txt").write_text("base\n", encoding="utf-8")
            git("add", "base.txt")
            git("commit", "-m", "initial")
            git("switch", "-c", "feature/default-merge")
            (repository / "feature.txt").write_text("feature\n", encoding="utf-8")
            git("add", "feature.txt")
            git("commit", "-m", "feat: feature", "-m", "Refs #64")
            remote_sha = git("rev-parse", "HEAD")
            git("switch", "master")
            (repository / "default.txt").write_text("default\n", encoding="utf-8")
            git("add", "default.txt")
            git("commit", "-m", "chore: live default advance")
            default_sha = git("rev-parse", "HEAD")
            git("switch", "feature/default-merge")
            git("merge", "--no-ff", "master", "-m", "merge live default\n\nRefs #64")
            local_sha = git("rev-parse", "HEAD")

            range_base = subject.push_validation_range_base(
                repository,
                remote_sha=remote_sha,
                local_sha=local_sha,
                default_range_base=default_sha,
            )
            self.assertEqual(range_base, default_sha)
            messages = subject.parse_commit_messages(
                subject._run_git(
                    repository, "log", "--reverse", "-z", "--format=%B", f"{range_base}..{local_sha}"
                )
            )
            self.assertNotIn("chore: live default advance", messages)
            subject.validate_contract(
                branch="feature/default-merge",
                default_branch="master",
                repository="HiroyukiFuruno/katana-render-runtime",
                commit_messages=messages,
                changed_paths=["feature.txt"],
                issue_loader=lambda number: self.issue(number) if number == 64 else None,
            )

    def test_non_fast_forward_push_falls_back_to_live_default_range(self) -> None:
        with patch.object(push_git, "_is_ancestor", return_value=False):
            self.assertEqual(
                subject.push_validation_range_base(
                    Path("/tmp/verify-push-range"),
                    remote_sha="a" * 40,
                    local_sha="b" * 40,
                    default_range_base="origin/master",
                ),
                "origin/master",
            )

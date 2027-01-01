from __future__ import annotations
import push_git
import push_remote_fetch
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueDefaultRefTest(PushIssueIssueFixtureBase):
    def test_remote_default_head_parser_accepts_live_main_response(self) -> None:
        sha = "a" * 40
        self.assertEqual(
            subject._parse_remote_default_head(
                f"ref: refs/heads/main\tHEAD\n{sha}\tHEAD\n"
            ),
            ("main", sha),
        )

    def test_remote_default_head_parser_rejects_malformed_response(self) -> None:
        malformed_responses = (
            "",
            f"{('a' * 40)}\tHEAD\n",
            f"ref: refs/tags/v1\tHEAD\n{('a' * 40)}\tHEAD\n",
            "ref: refs/heads/main\tHEAD\nnot-a-sha\tHEAD\n",
            f"ref: refs/heads/main\tHEAD\n{('a' * 40)}\tHEAD\nextra\n",
        )
        for raw in malformed_responses:
            with self.subTest(raw=raw):
                with self.assertRaises(subject.ContractViolation):
                    subject._parse_remote_default_head(raw)

    def test_default_ref_binding_fetches_stale_tracking_ref_from_live_remote(self) -> None:
        remote_sha = "a" * 40
        live_response = f"ref: refs/heads/main\tHEAD\n{remote_sha}\tHEAD"
        pushed_remote_url = "https://github.com/HiroyukiFuruno/katana-render-runtime.git"
        remote_calls: list[tuple[str, ...]] = []

        def run_git(_repository: Path, *arguments: str) -> str:
            if arguments == ("rev-parse", "refs/remotes/origin/main"):
                return remote_sha
            raise AssertionError(f"unexpected git invocation: {arguments}")

        def run_remote_git(_repository: Path, _failure: str, *arguments: str) -> str:
            remote_calls.append(arguments)
            if arguments == ("ls-remote", "--symref", pushed_remote_url, "HEAD"):
                return live_response
            if arguments == (
                "fetch",
                "--no-tags",
                "--no-write-fetch-head",
                pushed_remote_url,
                "+refs/heads/main:refs/remotes/origin/main",
            ):
                return ""
            raise AssertionError(f"unexpected remote git invocation: {arguments}")

        with (
            patch.object(push_git, "_run_git", side_effect=run_git),
            patch.object(push_remote_fetch, "_run_remote_git", side_effect=run_remote_git),
        ):
            self.assertEqual(
                subject._bind_remote_default_ref(
                    Path("/tmp/repository"),
                    remote="origin",
                    pushed_remote_url=pushed_remote_url,
                    repository_name="HiroyukiFuruno/katana-render-runtime",
                ),
                ("main", "origin/main"),
            )
        self.assertEqual(
            remote_calls.count(("ls-remote", "--symref", pushed_remote_url, "HEAD")),
            2,
        )
        self.assertIn(
            (
                "fetch",
                "--no-tags",
                "--no-write-fetch-head",
                pushed_remote_url,
                "+refs/heads/main:refs/remotes/origin/main",
            ),
            remote_calls,
        )

    def test_default_ref_binding_rejects_remote_advance_during_fetch(self) -> None:
        old_sha = "a" * 40
        current_sha = "b" * 40
        pushed_remote_url = "https://github.com/HiroyukiFuruno/katana-render-runtime.git"
        responses = iter(
            (
                f"ref: refs/heads/master\tHEAD\n{old_sha}\tHEAD",
                f"ref: refs/heads/master\tHEAD\n{current_sha}\tHEAD",
            )
        )

        def run_git(_repository: Path, *arguments: str) -> str:
            if arguments == ("rev-parse", "refs/remotes/origin/master"):
                return current_sha
            raise AssertionError(f"unexpected git invocation: {arguments}")

        def run_remote_git(_repository: Path, _failure: str, *arguments: str) -> str:
            if arguments == ("ls-remote", "--symref", pushed_remote_url, "HEAD"):
                return next(responses)
            if arguments == (
                "fetch",
                "--no-tags",
                "--no-write-fetch-head",
                pushed_remote_url,
                "+refs/heads/master:refs/remotes/origin/master",
            ):
                return ""
            raise AssertionError(f"unexpected remote git invocation: {arguments}")

        with (
            patch.object(push_git, "_run_git", side_effect=run_git),
            patch.object(push_remote_fetch, "_run_remote_git", side_effect=run_remote_git),
        ):
            with self.assertRaisesRegex(subject.ContractViolation, "検証中に更新"):
                subject._bind_remote_default_ref(
                    Path("/tmp/repository"),
                    remote="origin",
                    pushed_remote_url=pushed_remote_url,
                    repository_name="HiroyukiFuruno/katana-render-runtime",
                )

    def test_default_ref_binding_rejects_fetch_error(self) -> None:
        sha = "a" * 40
        pushed_remote_url = "https://github.com/HiroyukiFuruno/katana-render-runtime.git"

        def run_remote_git(_repository: Path, _failure: str, *arguments: str) -> str:
            if arguments == ("ls-remote", "--symref", pushed_remote_url, "HEAD"):
                return f"ref: refs/heads/master\tHEAD\n{sha}\tHEAD"
            if arguments[0] == "fetch":
                raise subject.ContractViolation("push remoteのdefault branch fetchに失敗しました")
            raise AssertionError(f"unexpected remote git invocation: {arguments}")

        with patch.object(push_remote_fetch, "_run_remote_git", side_effect=run_remote_git):
            with self.assertRaisesRegex(subject.ContractViolation, "fetchに失敗"):
                subject._bind_remote_default_ref(
                    Path("/tmp/repository"),
                    remote="origin",
                    pushed_remote_url=pushed_remote_url,
                    repository_name="HiroyukiFuruno/katana-render-runtime",
                )

    def test_default_ref_binding_rejects_push_repository_mismatch_before_network(self) -> None:
        with patch.object(push_remote_fetch, "_run_remote_git") as run_remote_git:
            with self.assertRaisesRegex(subject.ContractViolation, "一致しません"):
                subject._bind_remote_default_ref(
                    Path("/tmp/repository"),
                    remote="origin",
                    pushed_remote_url=(
                        "https://github.com/HiroyukiFuruno/other-repository.git"
                    ),
                    repository_name="HiroyukiFuruno/katana-render-runtime",
                )
        run_remote_git.assert_not_called()

from __future__ import annotations
import subprocess
from pathlib import Path
from unittest.mock import patch
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueHistoryInputTest(PushIssueIssueFixtureBase):
    def test_live_remote_failures_do_not_expose_stdout_stderr_or_credential_url(self) -> None:
        credential_url = "https://token:top-secret@example.invalid/repository.git"
        completed = subprocess.CompletedProcess(
            args=["git"],
            returncode=128,
            stdout=f"stdout includes {credential_url}",
            stderr=f"stderr includes {credential_url}",
        )
        with patch.object(subprocess, "run", return_value=completed):
            with self.assertRaises(subject.ContractViolation) as captured:
                subject._live_remote_default_head(Path("/tmp/repository"), credential_url)
        message = str(captured.exception)
        self.assertEqual(message, "push remoteのdefault branch取得に失敗しました")
        self.assertNotIn("top-secret", message)
        self.assertNotIn("example.invalid", message)

        with patch.object(subprocess, "run", return_value=completed):
            with self.assertRaises(subject.ContractViolation) as captured:
                subject._run_remote_git(
                    Path("/tmp/repository"),
                    "push remoteのdefault branch fetchに失敗しました",
                    "fetch",
                    credential_url,
                    "+refs/heads/master:refs/remotes/origin/master",
                )
        message = str(captured.exception)
        self.assertEqual(message, "push remoteのdefault branch fetchに失敗しました")
        self.assertNotIn("top-secret", message)
        self.assertNotIn("example.invalid", message)

    def test_name_status_paths_keeps_normal_rename_and_copy_paths(self) -> None:
        paths = subject.parse_name_status_paths(
            "M\0src/main.rs\0"
            "R100\0Cargo.lock\0renamed.txt\0"
            "C075\0Cargo.toml\0fixtures/Cargo.toml\0"
        )
        self.assertEqual(
            paths,
            [
                "src/main.rs",
                "Cargo.lock",
                "renamed.txt",
                "Cargo.toml",
                "fixtures/Cargo.toml",
            ],
        )

    def test_name_status_paths_rejects_malformed_or_truncated_records(self) -> None:
        for raw in (
            "M\0src/main.rs",
            "R100\0Cargo.lock\0",
            "C\0Cargo.lock\0renamed.txt\0",
            "R101\0Cargo.lock\0renamed.txt\0",
            "M100\0Cargo.lock\0",
            "Z\0unknown\0",
            "A\0\0",
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(subject.ContractViolation):
                    subject.parse_name_status_paths(raw)

    def test_commit_message_parser_preserves_empty_records_and_boundaries(self) -> None:
        messages = subject.parse_commit_messages(
            "feat: first\n\nRefs #64\n\0\0fix: third\n\nRefs #64\n\0"
        )
        self.assertEqual(
            messages,
            ["feat: first\n\nRefs #64\n", "", "fix: third\n\nRefs #64\n"],
        )

    def test_commit_message_parser_rejects_truncated_output(self) -> None:
        with self.assertRaisesRegex(subject.ContractViolation, "途中で切れています"):
            subject.parse_commit_messages("feat: missing NUL")

    def test_closing_issue_numbers_accepts_keywords_short_and_same_repo_urls(self) -> None:
        body = "\n".join(
            (
                "Closes #64",
                "fixed: https://github.com/HiroyukiFuruno/katana-render-runtime/issues/65",
                "RESOLVED #66",
                "Refs #67",
                "Fixes https://github.com/other/repository/issues/68",
            )
        )
        self.assertEqual(
            subject.closing_issue_numbers(
                body, "HiroyukiFuruno/katana-render-runtime"
            ),
            {64, 65, 66},
        )

    def test_closing_issue_numbers_requires_full_url_issue_number_boundary(self) -> None:
        body = "\n".join(
            (
                "Closes https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64",
                "Fixes https://github.com/HiroyukiFuruno/katana-render-runtime/issues/640",
                "Resolves https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64x",
            )
        )
        self.assertEqual(
            subject.closing_issue_numbers(
                body, "HiroyukiFuruno/katana-render-runtime"
            ),
            {64, 640},
        )

    def test_full_url_issue_references_require_a_strict_terminal(self) -> None:
        repository = "HiroyukiFuruno/katana-render-runtime"
        valid = (
            "Refs [https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64].\n"
            "Refs (https://github.com/HiroyukiFuruno/katana-render-runtime/issues/640)\n"
            "Refs 'https://github.com/HiroyukiFuruno/katana-render-runtime/issues/641'\n"
            'Refs "https://github.com/HiroyukiFuruno/katana-render-runtime/issues/642"'
        )
        self.assertEqual(subject.issue_numbers(valid, repository), {64, 640, 641, 642})
        self.assertEqual(subject.issue_numbers("changelog: avoid #64", repository), set())
        malformed = "Refs https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64x"
        self.assertEqual(subject.issue_numbers(malformed, repository), set())
        with self.assertRaisesRegex(subject.ContractViolation, "Issue参照"):
            self.validate(messages=[malformed])

        closing = "\n".join(
            (
                "Closes https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64)",
                "Fixes https://github.com/HiroyukiFuruno/katana-render-runtime/issues/640.",
                "Closes https://github.com/HiroyukiFuruno/katana-render-runtime/issues/641'",
                'Fixes https://github.com/HiroyukiFuruno/katana-render-runtime/issues/642"',
                "Resolves https://github.com/HiroyukiFuruno/katana-render-runtime/issues/64/extra",
            )
        )
        self.assertEqual(
            subject.closing_issue_numbers(closing, repository), {64, 640, 641, 642}
        )

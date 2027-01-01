from __future__ import annotations
import io
import os
import unittest
from unittest.mock import patch
from git_fixture_environment import GIT_FIXTURE_ENVIRONMENT, isolate_git_fixture_environment
import verify_push_issue as subject
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueUpdatesTest(PushIssueIssueFixtureBase):
    def test_git_fixture_environment_helper_restores_exact_original_state(self) -> None:
        expected_names = (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_COMMON_DIR",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_CEILING_DIRECTORIES",
            "GIT_DISCOVERY_ACROSS_FILESYSTEM",
            "GIT_PREFIX",
        )
        self.assertEqual(GIT_FIXTURE_ENVIRONMENT, expected_names)
        original = {"GIT_DIR": "original-dir", "GIT_PREFIX": "original-prefix"}
        with patch.dict(os.environ, original, clear=True):
            before = dict(os.environ)
            test_case = unittest.TestCase()
            isolate_git_fixture_environment(test_case)
            self.assertTrue(all(name not in os.environ for name in expected_names))
            os.environ["GIT_DIR"] = "mutated-dir"
            os.environ["GIT_WORK_TREE"] = "introduced-work-tree"

            test_case.doCleanups()

            self.assertEqual(os.environ, before)

    def test_temporary_git_fixtures_do_not_inherit_hook_repository_state(self) -> None:
        self.assertTrue(
            all(name not in os.environ for name in self._GIT_FIXTURE_ENVIRONMENT)
        )

    def test_read_push_input_does_not_wait_on_an_interactive_terminal(self) -> None:
        class InteractiveInput(io.StringIO):
            def isatty(self) -> bool:
                return True

            def read(self, *args: object, **kwargs: object) -> str:
                raise AssertionError("interactive stdin must not be read")

        self.assertEqual(subject._read_push_input(InteractiveInput()), "")
        self.assertEqual(
            subject._read_push_input(io.StringIO("push input\n")),
            "push input\n",
        )

    def test_parse_push_updates_rejects_nonempty_malformed_lines(self) -> None:
        with self.assertRaises(subject.ContractViolation):
            subject.parse_push_updates("refs/heads/topic deadbeef\n")

    def test_parse_push_updates_accepts_whitespace_only_input_as_empty(self) -> None:
        self.assertEqual(subject.parse_push_updates(" \n\t\n"), ())

    def test_parse_push_updates_rejects_non_forty_hex_sha(self) -> None:
        with self.assertRaises(subject.ContractViolation):
            subject.parse_push_updates(
                f"refs/heads/topic {'0123456789abcdef0123456789abcdef0123456g'} "
                f"refs/heads/topic {'0' * 40}\n"
            )

    def test_parse_push_updates_rejects_invalid_local_or_remote_refs(self) -> None:
        for local_ref, remote_ref in (
            ("topic", "refs/heads/topic"),
            ("refs/heads/topic", "refs/heads/"),
            ("refs/heads/topic space", "refs/heads/topic"),
        ):
            with self.subTest(local_ref=local_ref, remote_ref=remote_ref):
                with self.assertRaises(subject.ContractViolation):
                    subject.parse_push_updates(
                        f"{local_ref} {'1' * 40} {remote_ref} {'2' * 40}\n"
                    )

    def test_parse_push_updates_accepts_delete_marker_and_skips_deleted_branch(self) -> None:
        updates = subject.parse_push_updates(
            f"(delete) {'0' * 40} refs/heads/obsolete {'1' * 40}\n"
        )
        self.assertEqual(
            subject.pushed_branch_updates(updates, default_branch="master"),
            (),
        )

    def test_parse_push_updates_accepts_revision_expression_as_local_ref(self) -> None:
        local_sha = "1" * 40
        remote_sha = "0" * 40
        self.assertEqual(
            subject.parse_push_updates(
                f"HEAD~ {local_sha} refs/heads/topic {remote_sha}\n"
            ),
            (("HEAD~", local_sha, "refs/heads/topic", remote_sha),),
        )

    def test_parse_push_updates_accepts_object_id_and_revspec_local_refs(self) -> None:
        local_sha = "1" * 40
        remote_sha = "0" * 40
        updates = subject.parse_push_updates(
            "\n".join(
                (
                    f"{'a' * 40} {local_sha} refs/heads/topic {remote_sha}",
                    f"feature~2 {local_sha} refs/heads/other {remote_sha}",
                )
            )
            + "\n"
        )
        self.assertEqual(
            updates,
            (
                ("a" * 40, local_sha, "refs/heads/topic", remote_sha),
                ("feature~2", local_sha, "refs/heads/other", remote_sha),
            ),
        )

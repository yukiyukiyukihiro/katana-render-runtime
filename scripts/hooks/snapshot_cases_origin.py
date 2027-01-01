from __future__ import annotations
import review_command_io
import json
from collections.abc import Callable
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from local_review_state import ReviewError, issue_context
from snapshot_cases_support import CANONICAL_REPOSITORY


class RepositoryOriginIdentityTest(unittest.TestCase):
    def issue_payload(self, repository: str = CANONICAL_REPOSITORY) -> dict[str, object]:
        return {
            "number": 105,
            "title": "Fixture issue",
            "body": "Expected behavior",
            "state": "open",
            "html_url": f"https://github.com/{repository}/issues/105",
        }

    def command_for_origin(
        self, origin: str, api_calls: list[list[str]]
    ) -> Callable[[list[str], Path, bytes | None], str]:
        def fake_command(arguments: list[str], root: Path, input_bytes: bytes | None = None) -> str:
            if arguments == ["git", "remote", "get-url", "origin"]:
                return origin
            api_calls.append(arguments)
            return json.dumps(self.issue_payload())

        return fake_command

    def test_case_variants_use_canonical_api_and_html_url_identity(self) -> None:
        origins = (
            "https://github.com/hiroyukifuruno/KATANA-RENDER-RUNTIME.git",
            "git@github.com:HiroyukiFuruno/Katana-Render-Runtime.git",
        )
        for origin in origins:
            with self.subTest(origin=origin):
                api_calls: list[list[str]] = []
                with patch.object(review_command_io, "command", self.command_for_origin(origin, api_calls)):
                    result = issue_context(Path("."), [105])

                self.assertEqual(result[0]["html_url"],
                                 f"https://github.com/{CANONICAL_REPOSITORY}/issues/105")
                self.assertEqual(api_calls, [["gh", "api", "--hostname", "github.com",
                                              f"repos/{CANONICAL_REPOSITORY}/issues/105"]])

    def test_issue_api_pins_github_host_when_gh_host_environment_targets_enterprise(self) -> None:
        invocations: list[tuple[list[str], dict[str, object]]] = []

        def fake_run(arguments: list[str], **options: object) -> SimpleNamespace:
            invocations.append((arguments, options))
            if arguments[2] == "git":
                return SimpleNamespace(stdout="https://github.com/HiroyukiFuruno/katana-render-runtime.git\n")
            if arguments[2] == "gh":
                return SimpleNamespace(stdout=json.dumps(self.issue_payload()))
            raise AssertionError(f"unexpected executable: {arguments}")

        with patch.dict("os.environ", {"GH_HOST": "enterprise.example"}), \
                patch.object(shutil, "which", return_value="/test-bin/rtk"), \
                patch.object(subprocess, "run", side_effect=fake_run):
            result = issue_context(Path("."), [105])

        api_arguments, api_options = invocations[-1]
        self.assertEqual(
            api_arguments,
            ["/test-bin/rtk", "proxy", "gh", "api", "--hostname", "github.com",
             f"repos/{CANONICAL_REPOSITORY}/issues/105"],
        )
        api_environment = api_options["env"]
        if not isinstance(api_environment, dict):
            raise AssertionError("subprocess environment must be a mapping")
        self.assertEqual(api_environment.get("GH_HOST"), "enterprise.example")
        self.assertEqual(result[0]["html_url"], f"https://github.com/{CANONICAL_REPOSITORY}/issues/105")

    def test_non_github_and_different_repository_origins_are_rejected(self) -> None:
        origins = (
            "https://example.com/HiroyukiFuruno/katana-render-runtime.git",
            "https://github.com/HiroyukiFuruno/katana-render-runtime-extra.git",
        )
        for origin in origins:
            with self.subTest(origin=origin):
                api_calls: list[list[str]] = []
                with patch.object(review_command_io, "command", self.command_for_origin(origin, api_calls)):
                    with self.assertRaises(ReviewError):
                        issue_context(Path("."), [105])
                self.assertEqual(api_calls, [])

    def test_noncanonical_api_html_url_is_rejected_after_canonical_request(self) -> None:
        api_calls: list[list[str]] = []

        def fake_command(arguments: list[str], root: Path, input_bytes: bytes | None = None) -> str:
            if arguments == ["git", "remote", "get-url", "origin"]:
                return "https://github.com/hiroyukifuruno/katana-render-runtime.git"
            api_calls.append(arguments)
            return json.dumps(self.issue_payload("hiroyukifuruno/katana-render-runtime"))

        with patch.object(review_command_io, "command", fake_command):
            with self.assertRaisesRegex(ReviewError, "URL does not match"):
                issue_context(Path("."), [105])
        self.assertEqual(api_calls, [["gh", "api", "--hostname", "github.com",
                                      f"repos/{CANONICAL_REPOSITORY}/issues/105"]])

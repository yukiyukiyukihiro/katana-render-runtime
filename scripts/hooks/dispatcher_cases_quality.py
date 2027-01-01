from __future__ import annotations
import os
from unittest import mock
from dispatcher_cases_support import SCRIPT
from dispatcher_cases_fixture import DispatcherFixtureBase


class DispatcherQualityTest(DispatcherFixtureBase):
    def test_issue_contract_and_head_binding_run_before_and_after_repository_check(self) -> None:
        result = self.run_dispatcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.log.read_text(encoding="utf-8").splitlines(),
            ["issue", "head-guard", "check:unset:unset", "head-guard"],
        )

    def test_python_selection_supports_both_homebrew_macos_prefixes(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("for homebrew_bin in /opt/homebrew/bin /usr/local/bin;", source)

    def test_test_python_override_is_preserved(self) -> None:
        result = self.run_dispatcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.log.read_text(encoding="utf-8").splitlines(),
            ["issue", "head-guard", "check:unset:unset", "head-guard"],
        )

    def test_repository_check_scrubs_the_calling_hook_git_state(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "GIT_DIR": str(self.repository / ".git"),
                "GIT_WORK_TREE": str(self.repository),
            },
            clear=False,
        ):
            result = self.run_dispatcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.log.read_text(encoding="utf-8").splitlines(),
            ["issue", "head-guard", "check:unset:unset", "head-guard"],
        )

    def test_repository_check_failure_stops_after_precheck(self) -> None:
        result = self.run_dispatcher(just_exit=19)
        self.assertEqual(result.returncode, 19)
        self.assertEqual(
            self.log.read_text(encoding="utf-8").splitlines(),
            ["issue", "head-guard", "check:unset:unset"],
        )

    def test_push_updates_survive_repository_check_stdin_consumption(self) -> None:
        update = (
            "refs/heads/topic "
            + "1" * 40
            + " refs/heads/topic "
            + "0" * 40
            + "\n"
        )
        result = self.run_dispatcher(
            push_input=update,
            just_consume_stdin=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.issue_stdin.read_text(encoding="utf-8"), update)
        self.assertEqual(
            self.log.read_text(encoding="utf-8").splitlines(),
            ["issue", "head-guard", "check:unset:unset", "head-guard"],
        )

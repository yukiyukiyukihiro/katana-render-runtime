from __future__ import annotations
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from dispatcher_cases_support import SCRIPT


class DispatcherFixtureBase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.repository = self.root / "repository"
        self.bin_directory = self.root / "bin"
        self.log = self.root / "order.log"
        self.issue_stdin = self.root / "issue-stdin.log"
        self.issue_arguments = self.root / "issue-arguments.log"
        self.remote_log = self.root / "review-remote.log"
        self.remote_url_log = self.root / "review-remote-url.log"
        self.origin_url = "https://example.test/repository.git"
        self.real_git = shutil.which("git")
        if self.real_git is None:
            raise RuntimeError("git is required")
        self.repository.mkdir()
        self.bin_directory.mkdir()
        subprocess.run(
            ["git", "init", "--initial-branch=master"],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "remote", "add", "origin", self.origin_url],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Hook test",
                "-c",
                "user.email=hook@example.test",
                "commit",
                "--allow-empty",
                "-m",
                "fixture",
            ],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        )
        self.write_executable(
            "just",
            '#!/bin/sh\nprintf "check:%s:%s\\n" "${GIT_DIR-unset}" "${GIT_WORK_TREE-unset}" >> "$ORDER_LOG"\n'
            'printf "%s\\n" "${REVIEW_REMOTE-unset}" > "$REVIEW_REMOTE_LOG"\n'
            'printf "%s\\n" "${REVIEW_REMOTE_URL-unset}" > "$REVIEW_REMOTE_URL_LOG"\n'
            'if [ "${JUST_CONSUME_STDIN:-0}" = "1" ]; then cat >/dev/null; fi\n'
            'exit "${JUST_EXIT:-0}"\n',
        )
        self.write_executable(
            "python3",
            '#!/bin/sh\n'
            'case "$1" in\n'
            '  scripts/hooks/verify_push_issue.py) printf "issue\\n" >> "$ORDER_LOG"; '
            'printf "%s\\n" "$*" > "$ISSUE_ARGUMENTS_LOG"; cat > "$ISSUE_STDIN_LOG" ;;\n'
            '  scripts/hooks/pre_push_head_guard.py) printf "head-guard\\n" >> "$ORDER_LOG"; '
            'cat >/dev/null ;;\n'
            '  scripts/hooks/release_self_review_gate.py) printf "self-review\\n" >> "$ORDER_LOG" ;;\n'
            '  scripts/hooks/run_locked_command.py) printf "scoped:%s\\n" "$*" >> "$ORDER_LOG" ;;\n'
            '  *) exit 2 ;;\n'
            'esac\nexit 0\n',
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def write_executable(self, name: str, content: str) -> None:
        path = self.bin_directory / name
        path.write_text(content, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def run_dispatcher(
        self,
        *,
        just_exit: int = 0,
        push_input: str = "",
        just_consume_stdin: bool = False,
        dispatcher_arguments: tuple[str, ...] = (),
        target_drift: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PATH"] = f"{self.bin_directory}:{environment['PATH']}"
        environment["ORDER_LOG"] = str(self.log)
        environment["ISSUE_STDIN_LOG"] = str(self.issue_stdin)
        environment["ISSUE_ARGUMENTS_LOG"] = str(self.issue_arguments)
        environment["REVIEW_REMOTE_LOG"] = str(self.remote_log)
        environment["REVIEW_REMOTE_URL_LOG"] = str(self.remote_url_log)
        environment["JUST_EXIT"] = str(just_exit)
        environment["JUST_CONSUME_STDIN"] = "1" if just_consume_stdin else "0"
        environment["TARGET_DRIFT"] = "1" if target_drift else "0"
        environment["TARGET_COUNT"] = str(self.root / "target-count")
        return subprocess.run(
            ["bash", str(SCRIPT), *dispatcher_arguments],
            cwd=self.repository,
            env=environment,
            input=push_input,
            capture_output=True,
            text=True,
            check=False,
        )

    def head_sha(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def switch_to_release_verify(self) -> None:
        subprocess.run(
            ["git", "switch", "-c", "release/verify"],
            cwd=self.repository,
            check=True,
            capture_output=True,
            text=True,
        )

    def prepare_os_fix(self) -> tuple[str, str]:
        branch = "release/os-fix-v0.4.27-153"
        subprocess.run(["git", "switch", "-c", branch], cwd=self.repository,
                       check=True, capture_output=True, text=True)
        self.write_executable(
            "git",
            '#!/bin/sh\n'
            'if [ "$1" = "ls-remote" ]; then\n'
            '  count=0; [ ! -f "$TARGET_COUNT" ] || count=$(cat "$TARGET_COUNT")\n'
            '  count=$((count + 1)); printf "%s\\n" "$count" > "$TARGET_COUNT"\n'
            '  if [ "$TARGET_DRIFT" = 1 ] && [ "$count" -gt 1 ]; then\n'
            '    printf "%040d\\trefs/heads/release/v0.4.27\\n" 2\n'
            '  else printf "%040d\\trefs/heads/release/v0.4.27\\n" 1; fi\n'
            'else\n'
            f'  exec "{self.real_git}" "$@"\n'
            'fi\n',
        )
        return branch, self.head_sha()

    def assert_quality_check_runs(
        self, push_input: str, dispatcher_arguments: tuple[str, ...] = ()
    ) -> None:
        result = self.run_dispatcher(
            push_input=push_input, dispatcher_arguments=dispatcher_arguments
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("check:unset:unset", self.log.read_text(encoding="utf-8"))

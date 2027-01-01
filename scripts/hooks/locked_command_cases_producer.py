from __future__ import annotations
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from local_review_lock import review_lock
from local_review_state import ReviewError
from run_locked_command import (
    _LockContentionError,
    _acquire_lock,
    _main,
    run_locked_command,
)
from locked_command_cases_fixture import LockedCommandFixtureBase


class LockedCommandProducerTest(LockedCommandFixtureBase):
    def test_performance_coverage_mode_holds_only_root_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            terminal_lock, producer_lock, marker, just = self._performance_coverage_fixture(root)

            with review_lock(terminal_lock), patch.dict(os.environ, {"PATH": str(just.parent)}):
                status = run_locked_command(
                    ["--performance-coverage"],
                    terminal_lock,
                    producer_lock,
                    root,
                )

            self.assertEqual(status, 0)
            self.assertEqual(marker.read_text(encoding="utf-8"), "ran")

    def test_performance_coverage_mode_rejects_busy_root_lock_and_extra_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            terminal_lock, producer_lock, marker, just = self._performance_coverage_fixture(root)

            with patch.dict(os.environ, {"PATH": str(just.parent)}):
                with review_lock(producer_lock):
                    with self.assertRaises(ReviewError):
                        run_locked_command(
                            ["--performance-coverage"],
                            terminal_lock,
                            producer_lock,
                            root,
                        )
                self.assertFalse(marker.exists())
                self.assertEqual(
                    run_locked_command(
                        ["--performance-coverage", "--", "arbitrary-command"],
                        terminal_lock,
                        producer_lock,
                        root,
                    ),
                    2,
                )
                self.assertFalse(marker.exists())

    def test_busy_root_producer_rejects_child_and_releases_outer_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outer_lock = root / "outer/review.lock"
            producer_lock = root / "producer/root-nextest-producer.lock"
            sentinel = root / "child-ran"
            hooks = str(Path(__file__).parent)
            producer_lock.parent.mkdir(parents=True)
            code = """import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from local_review_state import ReviewError
from run_locked_command import run_locked_command
command = ["--protect-root-producer", "--", sys.executable, "-c",
           "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('ran')", sys.argv[4]]
try:
    run_locked_command(command, Path(sys.argv[2]), Path(sys.argv[3]))
except ReviewError:
    raise SystemExit(0)
raise SystemExit(9)
"""
            with review_lock(producer_lock):
                attempt = subprocess.run(
                    [sys.executable, "-c", code, hooks, str(outer_lock),
                     str(producer_lock), str(sentinel)],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(attempt.returncode, 0, attempt.stderr)
                self.assertFalse(sentinel.exists())
            with review_lock(outer_lock):
                self.assertTrue(outer_lock.exists())

    def test_child_launch_failure_releases_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "krr-terminal-report.lock"
            missing = Path(directory) / "missing-command"
            self.assertEqual(run_locked_command(["--", str(missing)], lock), 1)
            with review_lock(lock):
                self.assertTrue(lock.exists())

    def test_main_reports_lock_contention_without_traceback(self) -> None:
        for arguments in (["--", "child"], ["--performance-coverage"]):
            with self.subTest(arguments=arguments):
                stderr = io.StringIO()
                with patch(
                    "run_locked_command.run_locked_command",
                    side_effect=_LockContentionError("busy"),
                ), patch("run_locked_command.sys.stderr", stderr):
                    self.assertEqual(_main(arguments), 1)
                self.assertEqual(
                    stderr.getvalue(),
                    "another verification or update is active; retry after it finishes\n",
                )
                self.assertNotIn("Traceback", stderr.getvalue())

    def test_lock_body_review_error_is_not_reclassified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            error = ReviewError("body failure")
            with self.assertRaises(ReviewError) as raised:
                with _acquire_lock(Path(directory) / "review.lock"):
                    raise error
            self.assertIs(raised.exception, error)

    def test_invalid_command_is_rejected_without_locking(self) -> None:
        self.assertEqual(run_locked_command([]), 2)
        self.assertEqual(run_locked_command(["--"]), 2)
        self.assertEqual(run_locked_command(["--protect-root-producer"]), 2)
        self.assertEqual(run_locked_command(["--protect-root-producer", "--"]), 2)
        self.assertEqual(run_locked_command(["--performance-coverage", "extra"]), 2)

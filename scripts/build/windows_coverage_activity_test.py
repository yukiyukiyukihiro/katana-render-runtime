from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import windows_coverage_activity as activity


class WindowsCoverageActivityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.target = Path(self.directory.name)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def completed(self, stdout: str = "0\n", returncode: int = 0) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["powershell.exe"], returncode, stdout=stdout, stderr="")

    def test_idle_target_is_accepted(self) -> None:
        with patch.object(os, "name", "nt"), patch.object(
            subprocess, "run", return_value=self.completed()
        ) as run:
            activity.require_idle(self.target)
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertEqual(run.call_args.kwargs["env"]["KRR_WINDOWS_COVERAGE_TARGET"], str(self.target.resolve()))

    def test_active_target_is_rejected(self) -> None:
        with patch.object(os, "name", "nt"), patch.object(
            subprocess, "run", return_value=self.completed("1\n")
        ):
            with self.assertRaisesRegex(RuntimeError, "active build processes"):
                activity.require_idle(self.target)

    def test_query_failure_is_rejected(self) -> None:
        with patch.object(os, "name", "nt"), patch.object(
            subprocess, "run", return_value=self.completed("", 1)
        ):
            with self.assertRaisesRegex(RuntimeError, "query failed"):
                activity.require_idle(self.target)

    def test_query_timeout_is_rejected(self) -> None:
        with patch.object(os, "name", "nt"), patch.object(
            subprocess, "run", side_effect=subprocess.TimeoutExpired("powershell.exe", 30)
        ):
            with self.assertRaisesRegex(RuntimeError, "query failed"):
                activity.require_idle(self.target)

    def test_malformed_query_output_is_rejected(self) -> None:
        with patch.object(os, "name", "nt"), patch.object(
            subprocess, "run", return_value=self.completed("process details\n")
        ):
            with self.assertRaisesRegex(RuntimeError, "invalid count"):
                activity.require_idle(self.target)

    def test_non_windows_call_is_rejected_before_process_query(self) -> None:
        with patch.object(os, "name", "posix"), patch.object(subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "requires Windows"):
                activity.require_idle(self.target)
        run.assert_not_called()

    def test_missing_target_is_rejected(self) -> None:
        missing = self.target / "missing"
        with patch.object(os, "name", "nt"), patch.object(subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "cannot be resolved"):
                activity.require_idle(missing)
        run.assert_not_called()

    def test_query_script_filters_build_process_names_without_logging_rows(self) -> None:
        for name in ("cargo", "rustc", "rustdoc", "nextest", "build-script-build"):
            self.assertIn(name, activity._POWERSHELL)
        self.assertIn("Write-Output ([int]$activeCount)", activity._POWERSHELL)

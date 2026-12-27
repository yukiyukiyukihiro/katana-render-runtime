"""Contract tests for OS-limited command recording."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import cast
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))

import os_limited_fix_command as command


class OsLimitedFixCommandContractTest(unittest.TestCase):
    def test_run_records_argv_before_execution_and_separates_success_streams(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        run_dir = Path(holder.name)

        def successful_run(argv: tuple[str, ...], **kwargs: object) -> subprocess.CompletedProcess[str]:
            records = list(run_dir.glob("command-*/argv.json"))
            self.assertEqual(len(records), 1)
            payload = cast(dict[str, object], json.loads(records[0].read_text(encoding="utf-8")))
            self.assertEqual(payload["argv"], ["quality", "--check"])
            stdout = kwargs["stdout"]
            stderr = kwargs["stderr"]
            self.assertIsInstance(stdout, io.BufferedWriter)
            self.assertIsInstance(stderr, io.BufferedWriter)
            cast(io.BufferedWriter, stdout).write(b"out\n")
            cast(io.BufferedWriter, stderr).write(b"err\n")
            return subprocess.CompletedProcess(argv, 0)

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(subprocess, "run", side_effect=successful_run), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            observed = command.run("quality", "--check", run_dir=run_dir)
        record = next(run_dir.glob("command-*"))
        self.assertEqual(observed, "out\nerr\n")
        self.assertEqual(stdout.getvalue(), "out\n")
        self.assertEqual(stderr.getvalue(), "err\n")
        self.assertEqual((record / "stdout.raw").read_bytes(), b"out\n")
        self.assertEqual((record / "stderr.raw").read_bytes(), b"err\n")
        result = cast(dict[str, object], json.loads(
            (record / "result.json").read_text(encoding="utf-8")
        ))
        self.assertEqual(result["exit_code"], 0)

    def test_run_persists_failed_exit_code_and_streams_before_raising(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        run_dir = Path(holder.name)
        def failed_run(argv: tuple[str, ...], **kwargs: object) -> subprocess.CompletedProcess[str]:
            cast(io.BufferedWriter, kwargs["stdout"]).write(b"failed out\n")
            cast(io.BufferedWriter, kwargs["stderr"]).write(b"failed err\n")
            return subprocess.CompletedProcess(argv, 23)

        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(subprocess, "run", side_effect=failed_run), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(subprocess.CalledProcessError):
                command.run("quality", "--check", run_dir=run_dir)
        self.assertEqual(stdout.getvalue(), "failed out\n")
        self.assertEqual(stderr.getvalue(), "failed err\n")
        record = next(run_dir.glob("command-*"))
        result = cast(dict[str, object], json.loads(
            (record / "result.json").read_text(encoding="utf-8")
        ))
        self.assertEqual(result["exit_code"], 23)
        self.assertEqual((record / "stdout.raw").read_bytes(), b"failed out\n")
        self.assertEqual((record / "stderr.raw").read_bytes(), b"failed err\n")

    def test_run_persists_spawn_exception_before_reraising(self) -> None:
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        run_dir = Path(holder.name)
        with mock.patch.object(subprocess, "run", side_effect=OSError("spawn failed")):
            with self.assertRaisesRegex(OSError, "spawn failed"):
                command.run("quality", "--check", run_dir=run_dir)
        record = next(run_dir.glob("command-*"))
        result = cast(dict[str, object], json.loads(
            (record / "result.json").read_text(encoding="utf-8")
        ))
        self.assertEqual(result["error"], "spawn failed")
        self.assertIsNone(result["exit_code"])

from __future__ import annotations
import ctypes
import os
from collections.abc import Callable
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import local_review_windows_job as job_runner
from local_review_lock import review_lock
from windows_job_cases_support import LOCK_PROBE_PROGRAM, LOCK_RELEASE_PROGRAM, _WaitApi, review_programs


class WindowsJobRunnerIntegrationTest(unittest.TestCase):
    @staticmethod
    def wait_process_exit(pid: int) -> None:
        windows_ctypes: object = ctypes
        if not isinstance(windows_ctypes, job_runner._WindowsCtypes):
            raise AssertionError("Windows ctypes API is unavailable")
        kernel32 = windows_ctypes.WinDLL("kernel32", use_last_error=True)
        for name in ("OpenProcess", "WaitForSingleObject", "CloseHandle"):
            function: object = getattr(kernel32, name, None)
            if not isinstance(function, job_runner._KernelFunction) or not callable(function):
                raise AssertionError("Windows process-wait function is unavailable")
        if not isinstance(kernel32, _WaitApi):
            raise AssertionError("Windows process-wait API is unavailable")
        kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.WaitForSingleObject.restype = ctypes.c_uint32
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel32.OpenProcess(0x00100000, False, pid)
        if not handle:
            error = windows_ctypes.get_last_error()
            if type(error) is not int:
                raise AssertionError("invalid Windows last-error code")
            if error == 87:  # 87はERROR_INVALID_PARAMETERで、終了済みPIDだけを許容する。
                return
            exception = windows_ctypes.WinError(error)
            if not isinstance(exception, OSError):
                raise AssertionError("invalid Windows error")
            raise exception
        try:
            result = kernel32.WaitForSingleObject(handle, 10_000)
            if result != 0:
                raise AssertionError(f"process {pid} remained active (wait={result})")
        finally:
            kernel32.CloseHandle(handle)

    def execute_review(
        self, root: Path, *, timeout: float, job_factory: Callable[[], job_runner._Job] = job_runner._JobApi,
        expected_exception: type[Exception] = subprocess.TimeoutExpired,
    ) -> tuple[Path, Path]:
        parent_pid = root / "reviewer.pid"
        child_pid = root / "descendant.pid"
        _descendant, reviewer = review_programs(root)
        compile(reviewer, "<windows review command>", "exec")
        returncode = None
        if timeout < 10:
            with self.assertRaises(expected_exception):
                job_runner.run_review_process(
                    [sys.executable, "-c", reviewer, "timeout"], root, dict(os.environ),
                    "日本語 review", root / "stderr.log", timeout, job_factory=job_factory,
                )
        else:
            returncode = job_runner.run_review_process(
                [sys.executable, "-c", reviewer, "success"], root, dict(os.environ),
                "日本語 review", root / "stderr.log", timeout, job_factory=job_factory,
            )
            self.assertEqual(returncode, 0)
        deadline = time.monotonic() + 10
        while (not parent_pid.exists() or not child_pid.exists()) and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(parent_pid.exists())
        self.assertTrue(child_pid.exists())
        self.wait_process_exit(int(parent_pid.read_text()))
        self.wait_process_exit(int(child_pid.read_text()))
        return parent_pid, child_pid

    @unittest.skipUnless(os.name == "nt", "Windows Job Object integration")
    def test_job_cleans_descendants_after_successful_wrapper_exit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            self.execute_review(Path(temporary), timeout=10)

    @unittest.skipUnless(os.name == "nt", "Windows Job Object integration")
    def test_job_cleans_descendants_on_timeout_before_lock_release(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            lock = root / "review.lock"
            with review_lock(lock):
                self.execute_review(root, timeout=3)
                probe = subprocess.run(
                    [sys.executable, "-c", LOCK_PROBE_PROGRAM, str(lock)],
                    cwd=Path(__file__).parent, capture_output=True, text=True, check=True,
                )
                self.assertEqual(probe.stdout.strip(), "locked")
            subprocess.run(
                [sys.executable, "-c", LOCK_RELEASE_PROGRAM, str(lock)],
                cwd=Path(__file__).parent, check=True,
            )

from __future__ import annotations
import ctypes
import errno
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import local_review_windows_job as job_runner
from local_review_lock import review_lock
from local_review_state import ReviewError
from windows_job_cases_support import _FakeKernel32, _FakeKernelFunction, _LazyKernel32, windows_ctypes_fixture


class WindowsApiBoundaryUnitTest(unittest.TestCase):
    def test_nonwindows_job_api_is_unavailable_without_loading_library(self) -> None:
        with patch.object(os, "name", "posix"), patch.object(ctypes, "WinDLL", create=True) as library:
            with self.assertRaisesRegex(OSError, "Job Objects are unavailable"):
                job_runner._JobApi()
            library.assert_not_called()

    def test_kernel_binding_preserves_types_arguments_and_cleanup_order(self) -> None:
        kernel32 = _FakeKernel32()
        lazy_kernel32 = _LazyKernel32(kernel32)
        with windows_ctypes_fixture(lazy_kernel32):
            job = job_runner._JobApi()
            self.assertEqual(kernel32.CreateJobObjectW.argtypes, [ctypes.c_void_p, ctypes.c_wchar_p])
            self.assertIs(kernel32.CreateJobObjectW.restype, ctypes.c_void_p)
            signatures = (
                (kernel32.SetInformationJobObject, [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]),
                (kernel32.AssignProcessToJobObject, [ctypes.c_void_p, ctypes.c_void_p]),
                (kernel32.TerminateJobObject, [ctypes.c_void_p, ctypes.c_uint32]),
                (kernel32.QueryInformationJobObject, [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
                                                    ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)]),
                (kernel32.CloseHandle, [ctypes.c_void_p]),
            )
            for function, arguments in signatures:
                self.assertEqual(function.argtypes, arguments)
                self.assertIs(function.restype, ctypes.c_int)
            limits: object = getattr(kernel32.events[1][1][2], "_obj", None)
            assert isinstance(limits, job_runner._ExtendedLimitInformation)
            self.assertEqual(limits.BasicLimitInformation.LimitFlags, job_runner.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
            job.assign(91)
            job.terminate()
            job.wait_empty()
            job.close()
            job.close()
        self.assertEqual([name for name, _ in kernel32.events], ["create", "set", "assign", "terminate", "query", "close"])
        self.assertEqual(kernel32.events[0][1], (None, None))
        self.assertEqual(kernel32.events[1][1][:2], (73, job_runner.JOB_OBJECT_EXTENDED_LIMIT_INFORMATION))
        self.assertEqual(kernel32.events[1][1][3], ctypes.sizeof(job_runner._ExtendedLimitInformation))
        self.assertEqual(kernel32.events[2][1], (73, 91))
        self.assertEqual(kernel32.events[3][1], (73, 1))
        self.assertEqual(kernel32.events[4][1][:2], (73, job_runner.JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION))
        self.assertEqual(kernel32.events[4][1][3:], (ctypes.sizeof(job_runner._BasicAccountingInformation), None))
        self.assertEqual(kernel32.events[5][1], (73,))
        self.assertIsNone(job.handle)

    def test_invalid_handles_reject_before_configuring_limits(self) -> None:
        for handle in (True, "73", object()):
            kernel32 = _FakeKernel32()
            kernel32.CreateJobObjectW.result = handle
            with self.subTest(handle=handle), windows_ctypes_fixture(kernel32):
                with self.assertRaisesRegex(TypeError, "Job Object handle"):
                    job_runner._JobApi()
                self.assertEqual([name for name, _ in kernel32.events], ["create"])

    def test_invalid_last_error_or_error_object_is_rejected(self) -> None:
        scenarios = ((True, OSError(), "last-error code"), ("5", OSError(), "last-error code"),
                     (object(), OSError(), "last-error code"), (5, None, "Windows error"),
                     (5, "error", "Windows error"))
        for field, expected_calls in (("CreateJobObjectW", ["create"]),
                                      ("SetInformationJobObject", ["create", "set", "close"])):
            for code, error, message in scenarios:
                kernel32 = _FakeKernel32()
                function: object = getattr(kernel32, field)
                assert isinstance(function, _FakeKernelFunction)
                function.result = 0
                with self.subTest(field=field, code=code, error=error), \
                        windows_ctypes_fixture(kernel32, last_error=code, error_result=error):
                    with self.assertRaisesRegex(TypeError, message):
                        job_runner._JobApi()
                    self.assertEqual([name for name, _ in kernel32.events], expected_calls)

    def test_native_error_identity_and_failed_setup_cleanup_are_preserved(self) -> None:
        for field, expected_calls in (("CreateJobObjectW", ["create"]),
                                      ("SetInformationJobObject", ["create", "set", "close"])):
            kernel32 = _FakeKernel32()
            failure = OSError(5, "native denied")
            with self.subTest(field=field), windows_ctypes_fixture(kernel32, error_result=failure):
                function: object = getattr(kernel32, field)
                assert isinstance(function, _FakeKernelFunction)
                function.result = 0
                with self.assertRaises(OSError) as rejected:
                    job_runner._JobApi()
                self.assertIs(rejected.exception, failure)
                self.assertEqual([name for name, _ in kernel32.events], expected_calls)

    def test_noncallable_windows_api_or_kernel_function_is_rejected(self) -> None:
        for field in ("WinDLL", "WinError", "get_last_error"):
            kernel32 = _FakeKernel32()
            with self.subTest(field=field), windows_ctypes_fixture(kernel32), \
                    patch.object(ctypes, field, object()):
                with self.assertRaisesRegex(OSError, "ctypes API is unavailable"):
                    job_runner._JobApi()
                self.assertFalse(kernel32.events)
        kernel32 = _FakeKernel32()
        with windows_ctypes_fixture(kernel32), patch.object(kernel32, "CloseHandle", object()):
            with self.assertRaisesRegex(TypeError, "invalid kernel32 function"):
                job_runner._JobApi()
            self.assertFalse(kernel32.events)

    def test_windows_lock_keeps_native_arguments_and_closes_descriptor_on_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            lock = Path(temporary) / "review.lock"
            calls: list[tuple[int, int, int]] = []

            def locking(descriptor: int, mode: int, count: int) -> None:
                calls.append((descriptor, mode, count))

            module = SimpleNamespace(LK_NBLCK=2, locking=locking)
            with patch.dict(sys.modules, {"msvcrt": module}), patch.object(os, "name", "nt"):
                with review_lock(lock):
                    os.fstat(calls[0][0])
                self.assertEqual(calls[0][1:], (2, 1))
                with self.assertRaises(OSError):
                    os.fstat(calls[0][0])
            invalid_modules = (SimpleNamespace(LK_NBLCK=True, locking=locking),
                               SimpleNamespace(LK_NBLCK="2", locking=locking),
                               SimpleNamespace(LK_NBLCK=2, locking=object()))
            for invalid in invalid_modules:
                with self.subTest(module=invalid), patch.dict(sys.modules, {"msvcrt": invalid}), \
                        patch.object(os, "name", "nt"), patch("local_review_lock.os.close", wraps=os.close) as close:
                    with self.assertRaisesRegex(OSError, "file-lock API is unavailable"):
                        with review_lock(lock):
                            self.fail("invalid lock API admitted review")
                    close.assert_called_once()

    def test_windows_lock_reports_contention_and_closes_descriptor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            lock = Path(temporary) / "review.lock"
            for code in (errno.EACCES, errno.EAGAIN, errno.EBADF):
                def locking(descriptor: int, mode: int, count: int, error_code: int = code) -> None:
                    raise OSError(error_code, "native locking failure")

                module = SimpleNamespace(LK_NBLCK=2, locking=locking)
                expected = OSError if code == errno.EBADF else ReviewError
                with self.subTest(code=code), patch.dict(sys.modules, {"msvcrt": module}), \
                        patch.object(os, "name", "nt"), patch("local_review_lock.os.close", wraps=os.close) as close:
                    with self.assertRaises(expected):
                        with review_lock(lock):
                            self.fail("failed native locking admitted review")
                    close.assert_called_once()

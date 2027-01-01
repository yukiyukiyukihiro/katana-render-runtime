from __future__ import annotations

import ctypes
import os
import time
from typing import Protocol, runtime_checkable


LAUNCHER_ARGUMENT = "--local-review-launcher"


JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9


JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1


JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


@runtime_checkable
class _KernelFunction(Protocol):
    argtypes: list[type[object]] | None
    restype: type[object] | None

    def __call__(self, *arguments: object) -> object: ...


@runtime_checkable
class _Kernel32(Protocol):
    CreateJobObjectW: _KernelFunction
    SetInformationJobObject: _KernelFunction
    AssignProcessToJobObject: _KernelFunction
    TerminateJobObject: _KernelFunction
    QueryInformationJobObject: _KernelFunction
    CloseHandle: _KernelFunction


@runtime_checkable
class _WindowsCtypes(Protocol):
    def WinDLL(self, name: str, *, use_last_error: bool) -> object: ...
    def WinError(self, code: int) -> object: ...
    def get_last_error(self) -> object: ...


class _BasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _IoCounters(ctypes.Structure):
    _fields_ = [(field, ctypes.c_ulonglong) for field in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
    )]


class _ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimitInformation),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _BasicAccountingInformation(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_longlong),
        ("TotalKernelTime", ctypes.c_longlong),
        ("ThisPeriodTotalUserTime", ctypes.c_longlong),
        ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
        ("TotalPageFaultCount", ctypes.c_uint32),
        ("TotalProcesses", ctypes.c_uint32),
        ("ActiveProcesses", ctypes.c_uint32),
        ("TotalTerminatedProcesses", ctypes.c_uint32),
    ]


class _JobApi:
    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("Windows Job Objects are unavailable")
        windows_ctypes: object = ctypes
        if not isinstance(windows_ctypes, _WindowsCtypes) or not all((
            callable(windows_ctypes.WinDLL), callable(windows_ctypes.WinError),
            callable(windows_ctypes.get_last_error),
        )):
            raise OSError("Windows ctypes API is unavailable")
        self.windows_ctypes = windows_ctypes
        kernel32 = windows_ctypes.WinDLL("kernel32", use_last_error=True)
        # ctypesはAPIを遅延生成するため、静的なProtocol照合より先に実関数を取得する。
        for name in (
            "CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject",
            "TerminateJobObject", "QueryInformationJobObject", "CloseHandle",
        ):
            function: object = getattr(kernel32, name, None)
            if not isinstance(function, _KernelFunction) or not callable(function):
                raise TypeError("invalid kernel32 function")
        if not isinstance(kernel32, _Kernel32):
            raise TypeError("invalid kernel32 Job Object API")
        self.kernel32 = kernel32
        self.kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        self.kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        self.kernel32.SetInformationJobObject.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
        ]
        self.kernel32.SetInformationJobObject.restype = ctypes.c_int
        self.kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.kernel32.AssignProcessToJobObject.restype = ctypes.c_int
        self.kernel32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.kernel32.TerminateJobObject.restype = ctypes.c_int
        self.kernel32.QueryInformationJobObject.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32),
        ]
        self.kernel32.QueryInformationJobObject.restype = ctypes.c_int
        self.kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        self.kernel32.CloseHandle.restype = ctypes.c_int
        handle = self.kernel32.CreateJobObjectW(None, None)
        if handle is not None and type(handle) is not int:
            raise TypeError("invalid Job Object handle")
        self.handle: int | None = handle
        if not self.handle:
            raise self.windows_error()
        limits = _ExtendedLimitInformation()
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.kernel32.SetInformationJobObject(
            self.handle,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(limits),
            ctypes.sizeof(limits),
        ):
            try:
                error = self.windows_error()
            finally:
                self.close()
            raise error

    def windows_error(self) -> OSError:
        code = self.windows_ctypes.get_last_error()
        if type(code) is not int:
            raise TypeError("invalid Windows last-error code")
        error = self.windows_ctypes.WinError(code)
        if not isinstance(error, OSError):
            raise TypeError("invalid Windows error")
        return error

    def assign(self, process_handle: object) -> None:
        if not self.kernel32.AssignProcessToJobObject(self.handle, process_handle):
            raise self.windows_error()

    def terminate(self) -> None:
        if not self.kernel32.TerminateJobObject(self.handle, 1):
            raise self.windows_error()

    def wait_empty(self) -> None:
        while True:
            info = _BasicAccountingInformation()
            if not self.kernel32.QueryInformationJobObject(
                self.handle,
                JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
                ctypes.byref(info),
                ctypes.sizeof(info),
                None,
            ):
                raise self.windows_error()
            if info.ActiveProcesses == 0:
                return
            time.sleep(0.01)

    def close(self) -> None:
        if self.handle:
            handle = self.handle
            if not self.kernel32.CloseHandle(handle):
                raise self.windows_error()
            self.handle = None

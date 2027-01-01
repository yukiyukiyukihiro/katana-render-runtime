from __future__ import annotations
import ctypes
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from unittest.mock import patch
import local_review_windows_job as job_runner


if TYPE_CHECKING:
    _Event = str | tuple[str, object] | tuple[str, object, object]

class _FakeJob:
    def __init__(self, events: list[_Event], assign_error: Exception | None = None) -> None:
        self.events = events
        self.assign_error = assign_error

    def assign(self, process_handle: object) -> None:
        self.events.append(("assign", process_handle))
        if self.assign_error:
            raise self.assign_error

    def terminate(self) -> None:
        self.events.append("terminate")

    def wait_empty(self) -> None:
        self.events.append("empty")

    def close(self) -> None:
        self.events.append("close")

class _FakeHandle:
    def __init__(self, events: list[_Event]) -> None:
        self.events = events

    def Close(self) -> None:
        self.events.append("handle-close")

class _FakeStdin:
    def __init__(self, events: list[_Event]) -> None:
        self.events = events

    def close(self) -> None:
        self.events.append("stdin-close")

class _FakeProcess:
    def __init__(self, events: list[_Event], communicate_results: list[object], exit_code: object = 0) -> None:
        self.events = events
        self._handle = _FakeHandle(events)
        self.stdin = _FakeStdin(events)
        self.communicate_results = communicate_results
        self.returncode: object = None
        self.exit_code = exit_code
        self.killed = False

    def communicate(self, input: str | None = None, timeout: float | None = None) -> object:
        self.events.append(("communicate", input, timeout))
        result = self.communicate_results.pop(0)
        if isinstance(result, BaseException):
            raise result
        self.returncode = self.exit_code
        return result

    def poll(self) -> object:
        return self.returncode

    def kill(self) -> None:
        self.events.append("kill")
        self.killed = True
        self.returncode = -9

class _FakeKernelFunction:
    def __init__(self, name: str, events: list[tuple[str, tuple[object, ...]]], result: object = 1) -> None:
        self.name = name
        self.events = events
        self.result = result
        self.argtypes: list[type[object]] | None = None
        self.restype: type[object] | None = None

    def __call__(self, *arguments: object) -> object:
        self.events.append((self.name, arguments))
        return self.result

class _FakeKernel32:
    def __init__(self) -> None:
        self.events: list[tuple[str, tuple[object, ...]]] = []
        self.CreateJobObjectW = _FakeKernelFunction("create", self.events, 73)
        self.SetInformationJobObject = _FakeKernelFunction("set", self.events)
        self.AssignProcessToJobObject = _FakeKernelFunction("assign", self.events)
        self.TerminateJobObject = _FakeKernelFunction("terminate", self.events)
        self.QueryInformationJobObject = _FakeKernelFunction("query", self.events)
        self.CloseHandle = _FakeKernelFunction("close", self.events)

class _LazyKernel32:
    def __init__(self, kernel32: _FakeKernel32) -> None:
        self.kernel32 = kernel32

    def __getattr__(self, name: str) -> object:
        function: object = getattr(self.kernel32, name)
        setattr(self, name, function)
        return function

@contextmanager
def windows_ctypes_fixture(
    kernel32: object, *, last_error: object = 5, error_result: object = OSError("native error"),
) -> Iterator[None]:
    def library(name: str, *, use_last_error: bool) -> object:
        if name != "kernel32" or not use_last_error:
            raise AssertionError("kernel32 must retain use_last_error")
        return kernel32

    def win_error(code: int) -> object:
        if code != last_error:
            raise AssertionError("WinError must use the native last-error code")
        return error_result

    with patch.object(os, "name", "nt"), \
            patch.object(ctypes, "WinDLL", library, create=True), \
            patch.object(ctypes, "get_last_error", lambda: last_error, create=True), \
            patch.object(ctypes, "WinError", win_error, create=True):
        yield

@runtime_checkable
class _WaitApi(Protocol):
    OpenProcess: job_runner._KernelFunction
    WaitForSingleObject: job_runner._KernelFunction
    CloseHandle: job_runner._KernelFunction

LOCK_PROBE_PROGRAM = (
    "import sys\nfrom pathlib import Path\n"
    "from local_review_lock import review_lock\n"
    "from local_review_state import ReviewError\n"
    "try:\n with review_lock(Path(sys.argv[1])): pass\n"
    "except ReviewError: print('locked')\n"
)

LOCK_RELEASE_PROGRAM = (
    "import sys\nfrom pathlib import Path\n"
    "from local_review_lock import review_lock\n"
    "with review_lock(Path(sys.argv[1])): pass\n"
)

def review_programs(root: Path) -> tuple[str, str]:
    parent_pid = root / "reviewer.pid"
    child_pid = root / "descendant.pid"
    descendant = (
        "import os,sys,time; from pathlib import Path; "
        "Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(3600)"
    )
    reviewer = (
        "import os,subprocess,sys,time\nfrom pathlib import Path\n"
        "assert sys.stdin.buffer.read().decode('utf-8') == '日本語 review'\n"
        f"subprocess.Popen([sys.executable,'-c',{descendant!r},{str(child_pid)!r}])\n"
        f"Path({str(parent_pid)!r}).write_text(str(os.getpid()))\n"
        "deadline=time.monotonic()+10\n"
        f"while not Path({str(child_pid)!r}).exists() and time.monotonic()<deadline: time.sleep(.01)\n"
        "if sys.argv[1] == 'timeout': time.sleep(3600)\n"
    )
    return descendant, reviewer

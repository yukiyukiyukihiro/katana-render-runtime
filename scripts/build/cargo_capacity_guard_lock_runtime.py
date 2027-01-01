from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol, TextIO, runtime_checkable


"""Cross-platform locks and conservative active-process checks.

On Windows, process inspection is intentionally unavailable and cleanup is
skipped safely rather than attempting an unverified automatic sweep.
"""


@runtime_checkable
class _PosixLockApi(Protocol):
    LOCK_EX: int
    LOCK_NB: int
    LOCK_UN: int

    def flock(self, descriptor: int, operation: int) -> None: ...

    def lockf(self, descriptor: int, operation: int, length: int = 0,
              start: int = 0, whence: int = 0) -> None: ...


@runtime_checkable
class _WindowsLockApi(Protocol):
    LK_LOCK: int
    LK_NBLCK: int
    LK_UNLCK: int

    def locking(self, descriptor: int, operation: int, count: int) -> None: ...


def _windows_lock_api() -> _WindowsLockApi:
    import msvcrt

    value: object = msvcrt
    if (not isinstance(value, _WindowsLockApi) or not callable(value.locking)
            or any(type(mode) is not int for mode in (value.LK_LOCK, value.LK_NBLCK, value.LK_UNLCK))):
        raise RuntimeError("Windows file-lock API is unavailable")
    return value


fcntl: _PosixLockApi | None

if os.name != "nt":
    import fcntl as _fcntl_module

    if not isinstance(_fcntl_module, _PosixLockApi):
        raise RuntimeError("POSIX file-lock API is unavailable")
    fcntl = _fcntl_module
else:  # pragma: no cover - exercised on Windows
    fcntl = None


class GuardLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.handle: TextIO | None = None

    def __enter__(self) -> GuardLock:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+")
        self.handle.seek(0)
        try:
            if os.name == "nt":
                windows_lock = _windows_lock_api()
                windows_lock.locking(self.handle.fileno(), windows_lock.LK_LOCK, 1)
            else:
                if fcntl is None:
                    raise RuntimeError("POSIX file-lock API is unavailable")
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX)
        except BaseException:
            self.handle.close()
            self.handle = None
            raise
        return self

    def __exit__(self, *_: object) -> None:
        if self.handle is None:
            return
        try:
            self.handle.seek(0)
            if os.name == "nt":
                windows_lock = _windows_lock_api()
                windows_lock.locking(self.handle.fileno(), windows_lock.LK_UNLCK, 1)
            else:
                if fcntl is None:
                    raise RuntimeError("POSIX file-lock API is unavailable")
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None

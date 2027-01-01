from __future__ import annotations
import contextlib
import os
import subprocess
import sys
from unittest.mock import patch
from pathlib import Path
from collections.abc import Iterator
from types import SimpleNamespace
from typing import IO, Literal, TextIO


@contextlib.contextmanager
def windows_lock_fixture(
    events: list[tuple[int, int, int]], failure: BaseException | None = None,
) -> Iterator[tuple[SimpleNamespace, list[TextIO], list[int]]]:
    handles: list[TextIO] = []
    descriptors: list[int] = []
    native_open = Path.open
    native_fdopen = os.fdopen
    native_path = type(Path.cwd())

    def remember(handle: TextIO) -> TextIO:
        handles.append(handle)
        descriptors.append(handle.fileno())
        return handle

    def open_guard(path: Path, mode: str) -> TextIO:
        if mode != "a+":
            raise AssertionError("guard lock must preserve a+ mode")
        handle = native_open(path, "a+")
        return remember(handle)

    def open_profile(descriptor: int, mode: str) -> TextIO:
        if mode != "a+":
            raise AssertionError("profile lock must preserve a+ mode")
        return remember(native_fdopen(descriptor, "a+"))

    def locking(descriptor: int, operation: int, count: int) -> None:
        events.append((descriptor, operation, count))
        if failure is not None:
            raise failure

    module = SimpleNamespace(LK_LOCK=1, LK_NBLCK=2, LK_UNLCK=3, locking=locking)
    # Windows APIだけを差し替え、FDの実検証には実OSのPathを維持する。
    with patch.dict(sys.modules, {"msvcrt": module}), patch('os.name', "nt"), \
            patch("cargo_capacity_guard_lock_profiles.Path", native_path), \
            patch.object(Path, "open", open_guard), patch.object(os, "fdopen", open_profile):
        yield module, handles, descriptors


@contextlib.contextmanager
def incremental_session_lock_holder(
    lock_path: Path, mode: Literal["shared", "exclusive"],
) -> Iterator[IO[str]]:
    operation = "LOCK_SH" if mode == "shared" else "LOCK_EX"
    if sys.platform.startswith("linux"):
        lock_call = f"fcntl.flock(h.fileno(),fcntl.{operation})"
    else:
        lock_call = f"fcntl.lockf(h.fileno(),fcntl.{operation})"
    child_code = (
        "import fcntl,sys; h=open(sys.argv[1],'r+'); "
        + lock_call
        + "; print('ready',flush=True); sys.stdin.read()"
    )
    child = subprocess.Popen(
        [sys.executable, "-c", child_code, str(lock_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        child_stdout = child.stdout
        if child_stdout is None:
            raise AssertionError("session lock holder stdout pipe was not created")
        yield child_stdout
    finally:
        if child.stdin is not None:
            try:
                child.stdin.close()
            except BrokenPipeError:
                pass
        try:
            child.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            child.terminate()
            try:
                child.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate()

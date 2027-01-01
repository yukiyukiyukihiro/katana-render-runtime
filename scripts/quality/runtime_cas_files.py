from __future__ import annotations

import hashlib
import os
import stat
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Literal
from moon_probe_inputs import (
    ROOT,
)


def _runtime_cas_real_parent(path: Path) -> None:
    relative = path.parent.relative_to(ROOT)
    current = ROOT
    for component in (".", *relative.parts):
        if component != ".":
            current = current / component
        metadata = current.lstat()
        if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
            raise RuntimeError("runtime CAS path has a non-directory parent")


def _runtime_cas_safe_file(path: Path) -> bytes:
    _runtime_cas_real_parent(path)
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
        raise RuntimeError("runtime CAS diagnostic path is not a private regular file")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "rb") as source:
        opened = os.fstat(source.fileno())
        if opened.st_ino != metadata.st_ino or opened.st_dev != metadata.st_dev:
            raise RuntimeError("runtime CAS diagnostic file changed while opening")
        return source.read()


def _runtime_cas_snapshot_files(
    paths: tuple[Path, ...],
) -> dict[Path, tuple[bytes, int]]:
    return {
        path: (_runtime_cas_safe_file(path), stat.S_IMODE(path.lstat().st_mode))
        for path in paths
    }


def _runtime_cas_files_match_snapshot(
    snapshot: Mapping[Path, tuple[bytes, int]],
) -> bool:
    return all(
        _runtime_cas_safe_file(path) == content
        and stat.S_IMODE(path.lstat().st_mode) == mode
        for path, (content, mode) in snapshot.items()
    )


def _runtime_cas_restore_file(path: Path, content: bytes, mode: int) -> None:
    _runtime_cas_real_parent(path)
    try:
        existing = path.lstat()
    except FileNotFoundError:
        existing = None
    if existing is not None and (
        stat.S_ISLNK(existing.st_mode)
        or not stat.S_ISREG(existing.st_mode)
        or existing.st_nlink != 1
    ):
        raise RuntimeError("runtime CAS restore target is not a private regular file")
    temporary = path.with_name(f".{path.name}.restore-{time.time_ns()}")
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        mode,
    )
    try:
        with os.fdopen(descriptor, "wb") as target:
            os.fchmod(target.fileno(), mode)
            target.write(content)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _runtime_cas_restore_entries(
    entries: Mapping[Path, tuple[bytes, int]],
) -> dict[str, str]:
    restored: dict[str, str] = {}
    errors: list[str] = []
    for path, (content, mode) in entries.items():
        try:
            _runtime_cas_restore_file(path, content, mode)
            if (
                _runtime_cas_safe_file(path) != content
                or stat.S_IMODE(path.lstat().st_mode) != mode
            ):
                raise RuntimeError("restored output differs from its saved bytes or mode")
            restored[str(path.relative_to(ROOT))] = hashlib.sha256(content).hexdigest()
        except Exception as error:
            errors.append(f"{path}: {error}")
    if errors:
        raise RuntimeError("runtime CAS restore errors: " + "; ".join(errors))
    return restored


def _runtime_cas_write_fd(descriptor: int, content: bytes) -> None:
    offset = 0
    while offset < len(content):
        offset += os.write(descriptor, content[offset:])
    os.fsync(descriptor)


RuntimeCasObserverRole = Literal["metadata", "build"]

from __future__ import annotations

import os
import re
import stat
import uuid
from pathlib import Path
from native_coverage_local_context import (
    _file_identity,
)


SCHEMA = "krr-native-nextest-retry-artifacts-v1"


TREE_PATHS = {
    "nextest": Path("target/nextest-root-state"),
    "llvmCov": Path("target/llvm-cov-target"),
}


_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _canonical_uuid(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return str(uuid.UUID(value)) == value
    except ValueError:
        return False


def _real_directory(path: Path) -> Path:
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("artifact directory path must be canonical and absolute")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        try:
            metadata = current.lstat()
        except OSError as error:
            raise ValueError(f"artifact directory is unavailable: {current}") from error
        if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
            raise ValueError(
                f"artifact directory has a symlink or non-directory ancestor: {current}"
            )
    try:
        resolved = path.resolve(strict=True)
    except OSError as error:
        raise ValueError(f"artifact directory is unavailable: {path}") from error
    if resolved != path:
        raise ValueError("artifact directory is not canonical")
    return path


def _open_directory(path: Path) -> int:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        return os.open(path, flags)
    except OSError as error:
        raise ValueError(
            f"artifact directory cannot be opened safely: {path}"
        ) from error


def _scan_run_directories(directory_fd: int, found: set[str]) -> None:
    before_directory = os.fstat(directory_fd)
    scan_fd = os.dup(directory_fd)
    try:
        with os.scandir(scan_fd) as iterator:
            names = sorted((entry.name for entry in iterator), key=os.fsencode)
    except OSError as error:
        raise ValueError("Nextest record tree cannot be read safely") from error
    finally:
        os.close(scan_fd)

    for name in names:
        try:
            before = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        except OSError as error:
            raise ValueError("Nextest record tree changed while scanning") from error
        if stat.S_ISLNK(before.st_mode):
            raise ValueError("Nextest record tree contains a symlink")
        if stat.S_ISDIR(before.st_mode):
            flags = (
                os.O_RDONLY
                | getattr(os, "O_DIRECTORY", 0)
                | getattr(os, "O_NOFOLLOW", 0)
            )
            try:
                child_fd = os.open(name, flags, dir_fd=directory_fd)
            except OSError as error:
                raise ValueError(
                    "Nextest record tree changed while scanning"
                ) from error
            try:
                if _file_identity(os.fstat(child_fd)) != _file_identity(before):
                    raise ValueError("Nextest record tree changed while scanning")
                if _canonical_uuid(name) and _has_regular_store(child_fd):
                    found.add(name)
                _scan_run_directories(child_fd, found)
                if _file_identity(os.fstat(child_fd)) != _file_identity(before):
                    raise ValueError("Nextest record tree changed while scanning")
            finally:
                os.close(child_fd)
        elif not stat.S_ISREG(before.st_mode):
            raise ValueError("Nextest record tree contains an unsupported entry")
    if _file_identity(os.fstat(directory_fd)) != _file_identity(before_directory):
        raise ValueError("Nextest record tree changed while scanning")


def _has_regular_store(run_fd: int) -> bool:
    try:
        metadata = os.stat("store.zip", dir_fd=run_fd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    except OSError as error:
        raise ValueError("Nextest store.zip cannot be inspected safely") from error
    if stat.S_ISLNK(metadata.st_mode):
        raise ValueError("Nextest store.zip is a symlink")
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("Nextest store.zip is not a regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        file_fd = os.open("store.zip", flags, dir_fd=run_fd)
    except OSError as error:
        raise ValueError("Nextest store.zip changed while scanning") from error
    try:
        if _file_identity(os.fstat(file_fd)) != _file_identity(metadata):
            raise ValueError("Nextest store.zip changed while scanning")
    finally:
        os.close(file_fd)
    return True

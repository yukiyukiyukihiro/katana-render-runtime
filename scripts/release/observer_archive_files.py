from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
from typing import BinaryIO


_SCHEMA = "krr-html-performance-observer-artifact-v1"


_MANIFEST_NAME = "manifest.json"


_LICENSE_NAME = "LICENSE.headless_shell"


_BUFFER_SIZE = 1024 * 1024


_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)


_DIRECTORY = getattr(os, "O_DIRECTORY", 0)


@dataclass(frozen=True)
class StableInput:
    path: Path
    sha256: str
    state: tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class FileRecord:
    root: Path
    source_path: str
    archive_path: str
    sha256: str
    size: int
    mode: int
    state: tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class VerifiedOutput:
    path: Path
    stream: BinaryIO
    sha256: str
    state: tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class ArtifactSummary:
    archive_sha256: str
    manifest_sha256: str
    file_count: int


class DigestingReader:
    def __init__(self, source: BinaryIO) -> None:
        self.source = source
        self.digest = hashlib.sha256()
        self.bytes_read = 0

    def read(self, size: int = -1) -> bytes:
        data = self.source.read(size)
        self.digest.update(data)
        self.bytes_read += len(data)
        return data


def _state(value: os.stat_result) -> tuple[int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
        value.st_mode,
    )


def _canonical_directory(path: Path) -> Path:
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("input directory is not canonical")
    value = path.lstat()
    if stat.S_ISLNK(value.st_mode) or not stat.S_ISDIR(value.st_mode):
        raise ValueError("input root is not a regular directory")
    return path


def _canonical_file(path: Path) -> Path:
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("input file is not canonical")
    value = path.lstat()
    if stat.S_ISLNK(value.st_mode) or not stat.S_ISREG(value.st_mode):
        raise ValueError("input is not a regular file")
    return path


def _open_relative(root: Path, relative: str) -> int:
    if not _NOFOLLOW or not _DIRECTORY:
        raise RuntimeError("secure no-follow file access is unavailable")
    parts = PurePosixPath(relative).parts
    directory_fd = os.open(root, os.O_RDONLY | _DIRECTORY | _NOFOLLOW)
    try:
        for part in parts[:-1]:
            next_fd = os.open(
                part,
                os.O_RDONLY | _DIRECTORY | _NOFOLLOW,
                dir_fd=directory_fd,
            )
            os.close(directory_fd)
            directory_fd = next_fd
        return os.open(
            parts[-1],
            os.O_RDONLY | _NOFOLLOW,
            dir_fd=directory_fd,
        )
    finally:
        os.close(directory_fd)


def _relative_state(root: Path, relative: str) -> tuple[int, int, int, int, int, int]:
    descriptor = _open_relative(root, relative)
    try:
        value = os.fstat(descriptor)
        if not stat.S_ISREG(value.st_mode):
            raise ValueError("runtime dependency is not a regular file")
        return _state(value)
    finally:
        os.close(descriptor)


def _read_stable(path: Path) -> tuple[bytes, StableInput]:
    _canonical_file(path)
    initial = _state(path.lstat())
    descriptor = os.open(path, os.O_RDONLY | _NOFOLLOW)
    try:
        if _state(os.fstat(descriptor)) != initial:
            raise ValueError("input changed before reading")
        chunks: list[bytes] = []
        while chunk := os.read(descriptor, _BUFFER_SIZE):
            chunks.append(chunk)
        if _state(os.fstat(descriptor)) != initial or _state(path.lstat()) != initial:
            raise ValueError("input changed while reading")
        data = b"".join(chunks)
        return data, StableInput(path, hashlib.sha256(data).hexdigest(), initial)
    finally:
        os.close(descriptor)

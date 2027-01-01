from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path
import native_coverage_result_cli as coverage_cli


RUN_ID_RE = re.compile(r"[0-9]+\Z")


REUSE_STATUS_SCHEMA = "krr-native-test-coverage-seed-v1"


MAX_MANIFEST_BYTES = 4 * 1024 * 1024


class CoverageReuseError(ValueError):
    """Raised when a signed coverage result cannot be reused safely."""


def _read_json(path: Path, label: str) -> object:
    value = coverage_cli._read_json(path, label)
    return value


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _snapshot_manifest(path: Path) -> bytes:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        initial = path.lstat()
        if not stat.S_ISREG(initial.st_mode) or initial.st_size > MAX_MANIFEST_BYTES:
            raise CoverageReuseError("coverage manifest must be a bounded regular file")
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as source:
            before = os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_MANIFEST_BYTES:
                raise CoverageReuseError("coverage manifest must be a bounded regular file")
            data = source.read(MAX_MANIFEST_BYTES + 1)
            after = os.fstat(source.fileno())
        if len(data) > MAX_MANIFEST_BYTES:
            raise CoverageReuseError("coverage manifest exceeds the size limit")
        def identity(value: os.stat_result) -> tuple[int, int, int, int, int, int]:
            return (value.st_dev, value.st_ino, value.st_mode, value.st_size,
                    value.st_mtime_ns, value.st_ctime_ns)

        if identity(before) != identity(after) or len(data) != after.st_size:
            raise CoverageReuseError("coverage manifest changed while being read")
        return data
    except OSError as error:
        raise CoverageReuseError("coverage manifest bytes are unavailable") from error


def _write_immutable(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o400)
    with os.fdopen(descriptor, "wb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
        os.fchmod(output.fileno(), 0o400)


def _immutable_copy(directory: Path, data: bytes) -> Path:
    path = directory / "manifest.json"
    _write_immutable(path, data)
    return path


def _assert_copy_unchanged(path: Path, expected: bytes) -> None:
    mode = path.lstat().st_mode
    if not stat.S_ISREG(mode) or stat.S_IMODE(mode) != 0o400:
        raise CoverageReuseError("private immutable manifest permissions changed")
    if _snapshot_manifest(path) != expected:
        raise CoverageReuseError("private immutable manifest changed during verification")


def _install_seed_copy(repo: Path, requested: Path, data: bytes) -> Path:
    output = requested if requested.is_absolute() else repo / requested
    try:
        relative = output.relative_to(repo)
    except ValueError as error:
        raise CoverageReuseError("seed cache output must be under repository tmp") from error
    if not relative.parts or relative.parts[0] != "tmp" or ".." in relative.parts:
        raise CoverageReuseError("seed cache output must be under repository tmp")
    cursor = repo
    for part in relative.parts[:-1]:
        cursor /= part
        if not cursor.exists():
            cursor.mkdir()
        mode = cursor.lstat().st_mode
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise CoverageReuseError("seed cache output parent must be a real directory")
    try:
        _write_immutable(output, data)
    except OSError as error:
        raise CoverageReuseError("fresh immutable seed copy could not be written") from error
    return output

from __future__ import annotations

import os
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader


@dataclass(frozen=True)
class RuntimeScriptRun:
    producer: str
    identity_sha256: str
    epoch: str
    process_exit: int
    raw_log_directory: str
    receipt_path: str
    reports: tuple[tuple[str, bytes], ...]


class RuntimeScriptProducerError(RuntimeError):
    """Raised when a fixed runtime-script producer cannot be trusted."""


_MAX_FAILED_CASES = 8


_MAX_IDENTIFIER_LENGTH = 160


_MAX_FAILURE_PROJECTION_LENGTH = 2048


def _ensure_directory(path: Path) -> None:
    missing: list[Path] = []
    current = path
    while not current.exists():
        missing.append(current)
        current = current.parent
    for component in reversed(missing):
        component.mkdir(mode=0o700)
    current = path
    while True:
        metadata = current.lstat()
        if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
            raise RuntimeScriptProducerError("runtime-script directory is not private")
        if current == current.parent:
            break
        current = current.parent
    if stat.S_IMODE(path.lstat().st_mode) != 0o700:
        raise RuntimeScriptProducerError("runtime-script directory is not private")


def _new_directory(parent: Path) -> Path:
    _ensure_directory(parent)
    for _ in range(16):
        candidate = parent / f"run-{secrets.token_hex(12)}"
        try:
            candidate.mkdir(mode=0o700)
        except FileExistsError:
            continue
        return candidate
    raise RuntimeScriptProducerError("runtime-script raw log directory unavailable")


def _lease(repo: Path, producer: str) -> tuple[Path, int, int]:
    directory = repo / "tmp" / "quality" / "runtime-script-results"
    _ensure_directory(directory)
    path = directory / f".{producer}.lease"
    try:
        descriptor = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
    except FileExistsError as error:
        raise RuntimeScriptProducerError("same runtime-script profile is already running") from error
    except OSError as error:
        raise RuntimeScriptProducerError("runtime-script lease unavailable") from error
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(f"producer={producer}\n".encode())
        stream.flush()
        os.fsync(stream.fileno())
    metadata = path.stat()
    return path, metadata.st_dev, metadata.st_ino


def _release_lease(path: Path, device: int, inode: int) -> None:
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode) or metadata.st_dev != device or metadata.st_ino != inode:
        raise RuntimeScriptProducerError("runtime-script lease changed before release")
    path.unlink()


def _write_exclusive(path: Path, data: bytes) -> None:
    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _open_raw(path: Path) -> BinaryIO:
    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    return os.fdopen(descriptor, "wb")


def _expected_files(argv: tuple[str, ...], producer: str) -> tuple[str, ...]:
    if argv[: len(recipe_reader.TEST_PREFIX)] != recipe_reader.TEST_PREFIX:
        raise RuntimeScriptProducerError("unsupported Bun producer command")
    files = argv[len(recipe_reader.TEST_PREFIX) :]
    if not files or any(
        not profiles.is_supported_test_path(path, producer) for path in files
    ):
        raise RuntimeScriptProducerError("Bun producer test inventory is unsupported")
    expected = profiles.fixed_profile_test_path(producer)
    if expected is not None and tuple(files) != (expected,):
        raise RuntimeScriptProducerError("Bun producer test inventory does not match profile")
    return tuple(path.removeprefix("./") for path in files)

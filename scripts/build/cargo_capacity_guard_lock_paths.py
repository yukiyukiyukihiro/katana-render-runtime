from __future__ import annotations

import os
import stat
from pathlib import Path
from collections.abc import Iterable

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_lock_types import _PathValue

from cargo_capacity_guard_lock_types import (
    KNOWN_PROFILE_NAMES, _Directory, _File, _Identity, _Stamp,
)


def _identity(value: os.stat_result) -> _Identity:
    return value.st_dev, value.st_ino, value.st_mode


def _stamp(value: os.stat_result) -> _Stamp:
    return (_identity(value), value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns, value.st_blocks)


def _is_profile(path: Path) -> bool:
    return (path / ".fingerprint").exists() or (path / "deps").is_dir() or bool(list(path.glob(".capacity-invalidated-*")))


def _checked_profile(path: Path, target: Path) -> bool:
    device = target.lstat().st_dev
    cursor = target
    for part in path.relative_to(target).parts:
        cursor /= part
        try:
            value = cursor.lstat()
        except FileNotFoundError:
            return False
        if not stat.S_ISDIR(value.st_mode) or value.st_dev != device:
            raise RuntimeError("profile directory kind or device boundary")
    return _is_profile(path)


def _profiles(target: Path) -> list[Path]:
    if not target.exists():
        return []
    profiles = []
    for child in target.iterdir():
        if not stat.S_ISDIR(child.lstat().st_mode):
            continue
        if _checked_profile(child, target):
            profiles.append(child)
        else:
            for suffix in ("debug", "release", "krr-coverage", "build/debug", "build/release"):
                profile = child / suffix
                if _checked_profile(profile, target):
                    profiles.append(profile)
    return profiles


def retained_profile_paths(target: Path, values: Iterable[_PathValue]) -> tuple[Path, ...]:
    profiles = []
    for value in values:
        path = Path(value)
        if not path.is_absolute():
            raise RuntimeError("retained profile must be an absolute path")
        try:
            parts = path.relative_to(target).parts
        except ValueError as exc:
            raise RuntimeError("retained profile escapes target") from exc
        if (not parts or parts[-1] not in KNOWN_PROFILE_NAMES
                or len(parts) > 3 or ".." in parts
                or (len(parts) == 3 and (parts[1] != "build" or parts[-1] not in {"debug", "release"}))):
            raise RuntimeError("retained profile is outside known profile scope")
        cursor = target
        for part in parts:
            cursor /= part
            try:
                info = cursor.lstat()
            except FileNotFoundError as exc:
                raise RuntimeError("retained profile does not exist") from exc
            if not stat.S_ISDIR(info.st_mode) or info.st_dev != target.lstat().st_dev:
                raise RuntimeError("retained profile directory kind or device boundary")
        profiles.append(path)
    return tuple(dict.fromkeys(profiles))


def _metadata_at(descriptor: int, name: str, device: int) -> os.stat_result:
    value = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
    if not stat.S_ISREG(value.st_mode) or value.st_dev != device:
        raise RuntimeError("artifact kind or device changed")
    return value


def _reference_metadata(path: Path, device: int) -> os.stat_result:
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        return _metadata_at(descriptor, path.name, device)
    finally:
        os.close(descriptor)


def _regular(path: Path, device: int) -> os.stat_result:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        value = os.fstat(descriptor)
        if (not stat.S_ISREG(value.st_mode) or value.st_dev != device
                or _stamp(value) != _stamp(path.lstat())):
            raise RuntimeError("artifact kind, device or identity changed")
        return value
    finally:
        os.close(descriptor)


def _fingerprint_files(root: Path, device: int) -> tuple[list[_File], list[_Directory]]:
    files: list[_File] = []
    directories: list[_Directory] = []
    def visit(path: Path) -> None:
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            value = os.fstat(descriptor)
            if value.st_dev != device or _identity(value) != _identity(path.lstat()):
                raise RuntimeError("fingerprint directory identity changed")
            names = sorted(os.listdir(descriptor))
            directories.append((path, _stamp(value), names))
            for name in names:
                child = path / name
                child_stat = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                kind = child_stat.st_mode
                if stat.S_ISDIR(kind):
                    visit(child)
                elif stat.S_ISREG(kind):
                    files.append((child, _metadata_at(descriptor, name, device)))
                else:
                    raise RuntimeError("unknown fingerprint kind; artifacts retained")
            if _stamp(value) != _stamp(os.fstat(descriptor)) or names != sorted(os.listdir(descriptor)):
                raise RuntimeError("fingerprint changed during selection")
        finally:
            os.close(descriptor)
    visit(root)
    return files, directories

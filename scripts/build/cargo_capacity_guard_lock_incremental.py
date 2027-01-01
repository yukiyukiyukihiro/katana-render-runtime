from __future__ import annotations

import os
import re
import stat
import sys
from pathlib import Path
from collections.abc import Sequence

from cargo_capacity_guard_lock_paths import _identity
from cargo_capacity_guard_lock_runtime import fcntl
from cargo_capacity_guard_lock_types import _Candidate, _Identity, _Inode


INCREMENTAL_INDEX_NAMES = {"dep-graph.bin", "query-cache.bin", "work-products.bin"}
_RUST_SESSION_NAME = re.compile(r"s-([0-9a-z]{10})-([0-9a-z]{7})-([0-9a-z]{25}|working)")
_RUST_SESSION_LOCK_PREFIX = re.compile(r"^(s-[0-9a-z]{10}-[0-9a-z]{7})-")
_WORKING_SESSION_FILE = "dep-graph.part.bin"


def _rust_session_parts(name: str) -> tuple[int, str] | None:
    match = _RUST_SESSION_NAME.fullmatch(name)
    if match is None:
        return None
    try:
        return int(match.group(1), 36), match.group(3)
    except ValueError:
        return None


def _rust_session_lock_name(name: str) -> str | None:
    match = _RUST_SESSION_LOCK_PREFIX.match(name)
    return None if match is None else f"{match.group(1)}.lock"


def _acquire_incremental_session_lock(
    owner: Path, owner_fd: int, session_name: str, device: int, protected: set[_Inode],
) -> tuple[int, Path, _Identity] | None:
    parts = _rust_session_parts(session_name)
    if parts is None or os.name == "nt" or fcntl is None:
        return None
    match = _RUST_SESSION_NAME.fullmatch(session_name)
    if match is None:
        return None
    lock_name = f"s-{match.group(1)}-{match.group(2)}.lock"
    descriptor: int | None = None
    try:
        before = os.stat(lock_name, dir_fd=owner_fd, follow_symlinks=False)
        if (not stat.S_ISREG(before.st_mode) or before.st_dev != device
                or before.st_nlink != 1):
            return None
        if (before.st_dev, before.st_ino) in protected:
            return None
        descriptor = os.open(lock_name, os.O_RDWR | os.O_NOFOLLOW, dir_fd=owner_fd)
        value = os.fstat(descriptor)
        if _identity(value) != _identity(before):
            os.close(descriptor)
            return None
        if sys.platform.startswith("linux"):
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            # rustc uses F_SETLK record locks on macOS and other non-Linux Unix.
            fcntl.lockf(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        after = os.stat(lock_name, dir_fd=owner_fd, follow_symlinks=False)
        if _identity(after) != _identity(value) or after.st_nlink != 1:
            os.close(descriptor)
            return None
        return descriptor, owner / lock_name, _identity(value)
    except (OSError, RuntimeError):
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        return None


def _known_session_members(
    session_fd: int, names: list[str], finalized: bool, cache_leaves_only: bool = False,
) -> bool:
    if finalized:
        indexes = INCREMENTAL_INDEX_NAMES.intersection(names)
        if cache_leaves_only:
            # graph欠落後の残cacheも再回収できるが、graphがある不完全な組は保持する。
            if "metadata.rmeta" not in names or ("dep-graph.bin" in indexes and indexes != INCREMENTAL_INDEX_NAMES):
                return False
        elif indexes != INCREMENTAL_INDEX_NAMES:
            return False
    else:
        if names != [_WORKING_SESSION_FILE]:
            return False
    for name in names:
        known = (name in INCREMENTAL_INDEX_NAMES or Path(name).suffix == ".o"
                 or cache_leaves_only and name == "metadata.rmeta") if finalized else name == _WORKING_SESSION_FILE
        if not known:
            return False
        try:
            value = os.stat(name, dir_fd=session_fd, follow_symlinks=False)
        except OSError:
            return False
        if not stat.S_ISREG(value.st_mode):
            return False
        if cache_leaves_only and name in INCREMENTAL_INDEX_NAMES and (
            value.st_nlink != 1 or getattr(value, "st_flags", 0) != 0
        ):
            return False
    return True


def _incremental_session(path: Path, profile: Path) -> Path | None:
    relative = path.relative_to(profile).parts
    if (len(relative) != 4 or relative[0] != "incremental"
            or re.fullmatch(r"s-[a-z0-9]+-[a-z0-9]+-[a-z0-9]+", relative[2]) is None
            or relative[2].endswith("-working")):
        return None
    return path.parent


def _incremental_index_closure(
    rows: Sequence[_Candidate], aliases: dict[_Inode, list[_Candidate]], sessions: dict[Path, Path],
    indexes: dict[Path, dict[str, _Candidate]], members: dict[Path, list[_Candidate]],
    protected: set[_Inode], cache_leaf_sessions: set[Path] | None = None,
    owned_members: dict[Path, list[_Candidate]] | None = None,
) -> dict[_Inode, list[_Candidate]] | None:
    pending = list(rows)
    closure: dict[_Inode, list[_Candidate]] = {}
    expanded_sessions: set[Path] = set()
    while pending:
        row = pending.pop()
        key = row[2].st_dev, row[2].st_ino
        if key in closure:
            continue
        linked = aliases[key]
        if key in protected or len(linked) != linked[0][2].st_nlink:
            return None
        closure[key] = linked
        for _, path, _ in linked:
            if owned_members is not None and path in owned_members:
                pending.extend(owned_members[path])
            session = sessions.get(path)
            if session is not None:
                index_rows = indexes[session]
                if (cache_leaf_sessions is None or session not in cache_leaf_sessions) and set(index_rows) != INCREMENTAL_INDEX_NAMES:
                    return None
                if session not in expanded_sessions:
                    expanded_sessions.add(session)
                    # WHY: indexだけを先に消すと、未選択の兄弟objectが次回unknownとして取り残される。
                    pending.extend(members[session])
    return closure

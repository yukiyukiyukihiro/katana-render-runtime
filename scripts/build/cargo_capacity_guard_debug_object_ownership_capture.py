"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
import logging
from pathlib import Path

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
    file_stamp,
)

from cargo_capacity_guard_debug_object_ownership_common import (
    ArchiveGroup, FileRows, ObjectGroup, _PROGRESS_LOGGER, _header as _header,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership


from cargo_capacity_guard_debug_object_ownership_query import classify, query
from cargo_capacity_guard_debug_object_ownership_finalize import finalize


def capture(
    self: DebugObjectOwnership,
    files: FileRows,
    references: Sequence[Path],
    candidates: frozenset[Path],
    needed_bytes: int = 0,
    groups: Sequence[ObjectGroup] = (),
) -> frozenset[Path]:
    return self._capture(files, references, candidates, needed_bytes, groups, ())


def capture_archives(
    self: DebugObjectOwnership,
    files: FileRows,
    references: Sequence[Path],
    groups: Sequence[ArchiveGroup],
    needed_bytes: int = 0,
) -> frozenset[Path]:
    if self.archive_tool is None:
        raise RuntimeError("debug consumer archive reader is unavailable")
    if self.snapshot is not None:
        raise RuntimeError("debug consumer archive snapshot cannot be replayed")
    candidates = frozenset(path for group in groups for path in group)
    return self._capture(files, references, candidates, needed_bytes, (), groups)


def _capture(
    self: DebugObjectOwnership,
    files: FileRows,
    references: Sequence[Path],
    candidates: frozenset[Path],
    needed_bytes: int,
    groups: Sequence[ObjectGroup],
    archive_groups: Sequence[ArchiveGroup],
) -> frozenset[Path]:
    from cargo_capacity_guard_lock import _fingerprint_files

    if self.snapshot is not None:
        raise RuntimeError("debug consumer snapshot cannot be replayed")
    self.verify()
    if not candidates:
        return frozenset()
    archive_candidates = frozenset(
        path for group in archive_groups for path in group
    )
    object_candidates = candidates - archive_candidates
    groups = self._closed_groups(files, object_candidates, groups)
    archive_groups = self._closed_archive_groups(
        files, archive_candidates, archive_groups
    )
    values = dict(files)
    available = sum(
        values[next(iter(objects))].st_blocks * 512 for objects, _ in groups
    )
    available += sum(
        values[next(iter(archives))].st_blocks * 512 for archives in archive_groups
    )
    if available < needed_bytes:
        return frozenset()
    current, directories = _fingerprint_files(
        self.target, self.target.stat().st_dev
    )
    if [(p, file_stamp(s)) for p, s in current] != [
        (p, file_stamp(s)) for p, s in files
    ]:
        raise RuntimeError("debug consumer input census changed")
    original = {p: file_stamp(s) for p, s in files}
    aliases = Counter((s.st_dev, s.st_ino) for _, s in files)
    closed = {
        (s.st_dev, s.st_ino)
        for _, s in files
        if aliases[(s.st_dev, s.st_ino)] == s.st_nlink
    }
    inode_headers: dict[tuple[int, int], tuple[FileStamp, bytes]] = {}
    path_headers: dict[Path, tuple[FileStamp, bytes]] = {}

    def header_for(path: Path, stamp: FileStamp) -> bytes:
        key = (stamp[0], stamp[1])
        cached = inode_headers.get(key) if key in closed else path_headers.get(path)
        if cached is not None:
            if cached[0] != stamp:
                raise RuntimeError(
                    "debug consumer input changed before header reuse"
                )
            return cached[1]
        header = _header(path, 16)
        if file_stamp(path.lstat()) != stamp:
            raise RuntimeError("debug consumer input changed while reading header")
        path_headers[path] = (stamp, header)
        if key in closed:
            inode_headers[key] = (stamp, header)
        return header

    directory_pins = tuple(
        (
            p,
            (s[0][0], s[0][1], s[0][2], getattr(p.lstat(), "st_flags", 0)),
            frozenset(names),
        )
        for p, s, names in directories
    )
    retained: dict[Path, FileStamp] = {}
    endpoints: set[Path] = set()
    kinds: dict[Path, int | None] = {}
    archive_member_cache: dict[Path, tuple[FileStamp, frozenset[str]]] = {}
    progress = _PROGRESS_LOGGER.isEnabledFor(logging.INFO)
    classify(
        files,
        references,
        original,
        header_for,
        progress,
        kinds,
        endpoints,
        retained,
    )
    consumed, consumed_archives, missing, archive_references = query(
        self,
        endpoints,
        archive_member_cache,
        header_for,
        retained,
        progress,
    )
    after_files, after_directories = _fingerprint_files(
        self.target, self.target.stat().st_dev
    )
    if [(p, file_stamp(s)) for p, s in after_files] != [
        (p, file_stamp(s)) for p, s in files
    ] or directories != after_directories:
        raise RuntimeError("debug consumer namespace changed during LLVM query")
    return finalize(
        self,
        groups,
        archive_groups,
        references,
        original,
        header_for,
        kinds,
        retained,
        progress,
        needed_bytes,
        values,
        directory_pins,
        archive_member_cache,
        consumed,
        consumed_archives,
        missing,
        archive_references,
    )

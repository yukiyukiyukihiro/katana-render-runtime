"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
    file_stamp,
)

from cargo_capacity_guard_debug_object_ownership_common import ArchiveGroup, FileRows, ObjectGroup
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership


def _closed_groups(
    self: DebugObjectOwnership,
    files: FileRows,
    candidates: frozenset[Path],
    groups: Sequence[ObjectGroup],
) -> tuple[ObjectGroup, ...]:
    values = dict(files)
    aliases: defaultdict[tuple[int, int], set[Path]] = defaultdict(set)
    indexes_by_session: defaultdict[Path, set[Path]] = defaultdict(set)
    for path, value in files:
        aliases[value.st_dev, value.st_ino].add(path)
        if path.name in {"dep-graph.bin", "query-cache.bin"}:
            indexes_by_session[path.parent].add(path)
    supplied = bool(groups)
    result = (
        tuple(groups)
        if supplied
        else tuple(
            (frozenset({p}), frozenset())
            for p, s in files
            if p in candidates and s.st_nlink == 1
        )
    )
    seen: set[Path] = set()
    for objects, indexes in result:
        if (
            not objects
            or not objects.issubset(candidates)
            or seen.intersection(objects)
        ):
            raise RuntimeError(
                "debug consumer object groups overlap or escape ownership"
            )
        if not objects.issubset(values) or not indexes.issubset(values):
            raise RuntimeError("debug consumer object group census is incomplete")
        stamps = {file_stamp(values[p]) for p in objects}
        if len(stamps) != 1:
            raise RuntimeError("debug consumer object group identity differs")
        value = values[next(iter(objects))]
        if (
            aliases[value.st_dev, value.st_ino] != set(objects)
            or len(objects) != value.st_nlink
            or getattr(value, "st_flags", 0) != 0
        ):
            raise RuntimeError("debug consumer object alias closure is incomplete")
        sessions = {
            p.parent for p in objects if p.parent != self.target / "debug/deps"
        }
        expected_indexes = frozenset(
            p for session in sessions for p in indexes_by_session[session]
        )
        if indexes != expected_indexes or any(
            values[p].st_nlink != 1 or getattr(values[p], "st_flags", 0) != 0
            for p in indexes
        ):
            raise RuntimeError("debug consumer object index closure differs")
        seen.update(objects)
    if supplied and seen != set(candidates):
        raise RuntimeError("debug consumer object groups do not cover ownership")
    return result


def _closed_archive_groups(
    self: DebugObjectOwnership,
    files: FileRows,
    candidates: frozenset[Path],
    groups: Sequence[ArchiveGroup],
) -> tuple[ArchiveGroup, ...]:
    values = dict(files)
    aliases: defaultdict[tuple[int, int], set[Path]] = defaultdict(set)
    for path, value in files:
        aliases[value.st_dev, value.st_ino].add(path)
    result = tuple(groups)
    seen: set[Path] = set()
    for group in result:
        if (
            not group
            or not group.issubset(candidates)
            or seen.intersection(group)
            or any(path.suffix != ".rlib" for path in group)
        ):
            raise RuntimeError(
                "debug consumer archive groups overlap or escape rlib ownership"
            )
        if not group.issubset(values):
            raise RuntimeError("debug consumer archive group census is incomplete")
        stamps = {file_stamp(values[path]) for path in group}
        if len(stamps) != 1:
            raise RuntimeError("debug consumer archive group identity differs")
        value = values[next(iter(group))]
        if (
            aliases[value.st_dev, value.st_ino] != set(group)
            or len(group) != value.st_nlink
            or getattr(value, "st_flags", 0) != 0
        ):
            raise RuntimeError("debug consumer archive alias closure is incomplete")
        seen.update(group)
    if seen != set(candidates):
        raise RuntimeError("debug consumer archive groups do not cover ownership")
    return result


def _archive_members(
    self: DebugObjectOwnership,
    path: Path,
    expected: FileStamp,
    cache: dict[Path, tuple[FileStamp, frozenset[str]]],
) -> frozenset[str]:
    if self.archive_tool is None:
        raise RuntimeError("debug consumer archive reader is unavailable")
    cached = cache.get(path)
    if cached is not None:
        if cached[0] != expected:
            raise RuntimeError("debug consumer archive changed before reader reuse")
        return cached[1]
    self._verify_inputs()
    if file_stamp(path.lstat()) != expected:
        raise RuntimeError("debug consumer archive changed before reading members")
    output = self.query([str(self.archive_tool.path), "-t", str(path)])
    members = tuple(output.splitlines())
    if (
        not members
        or any(not member or "\0" in member for member in members)
        or file_stamp(path.lstat()) != expected
    ):
        raise RuntimeError("debug consumer archive member listing is invalid")
    result = frozenset(members)
    cache[path] = expected, result
    self._verify_inputs()
    return result

"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from pathlib import Path

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
    file_stamp,
)


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership


def validate_selection(self: DebugObjectOwnership, paths: frozenset[Path]) -> None:
    self.verify()
    if self.snapshot is None:
        return
    allowed: set[Path] = set()
    for objects, indexes in self.snapshot.groups:
        if paths.intersection(objects):
            if not (objects | indexes).issubset(paths):
                raise RuntimeError(
                    "debug consumer finite admission requires complete object/index groups"
                )
            allowed.update(objects | indexes)
    for archives in self.snapshot.archive_groups:
        if paths.intersection(archives):
            if not archives.issubset(paths):
                raise RuntimeError(
                    "debug consumer finite admission requires complete archive groups"
                )
            allowed.update(archives)
    if not paths.issubset(allowed):
        raise RuntimeError(
            "debug consumer finite admission requires object-only selection and its exact indexes"
        )
    if self.selected is not None and self.selected != paths:
        raise RuntimeError("debug consumer finite selection changed")
    self.selected = paths


def record_owned_unlink(
    self: DebugObjectOwnership, path: Path, transition: FileStamp | None = None
) -> None:
    if self.snapshot is None:
        return
    self._verify_inputs()
    if self.selected is None or path not in self.selected or path in self.absent:
        raise RuntimeError(
            "debug consumer unlink is outside exact selected ownership"
        )
    try:
        path.lstat()
    except FileNotFoundError:
        pass
    else:
        raise RuntimeError("debug consumer owned unlink did not remove its path")
    previous = self.expected[path]
    inode = previous[:2]
    inode_aliases = self.expected_aliases.get(inode)
    if (
        inode_aliases is None
        or path not in inode_aliases
        or any(
            alias not in self.expected or self.expected[alias][:2] != inode
            for alias in inode_aliases
        )
    ):
        raise RuntimeError(
            "debug consumer alias index differs from expected ownership"
        )
    remaining = [
        alias
        for alias in inode_aliases
        if alias not in self.absent and alias != path
    ]
    if len(remaining) != previous[3] - 1:
        raise RuntimeError("debug consumer owned unlink alias count differs")
    if bool(remaining) != (transition is not None):
        raise RuntimeError(
            "debug consumer owned unlink transition is missing or unexpected"
        )
    actual: FileStamp | None = None
    for alias in remaining:
        value = file_stamp(alias.lstat())
        if (
            value != transition
            or value[:3] != previous[:3]
            or value[3] != previous[3] - 1
            or value[4:6] != previous[4:6]
            or value[7] != previous[7]
            or value[6] < previous[6]
            or actual is not None
            and value != actual
        ):
            raise RuntimeError("debug consumer alias changed after owned unlink")
        actual = value
    if actual is not None:
        self.expected.update((alias, actual) for alias in remaining)
    self.absent.add(path)

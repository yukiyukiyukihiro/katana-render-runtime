"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections import defaultdict
import os
from pathlib import Path

from cargo_capacity_guard_build_script_ownership import (
    file_stamp,
)


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership


def _verify_inputs(self: DebugObjectOwnership) -> None:
    self.input_check()
    pins = (self.tool,) + (() if self.finder is None else (self.finder,))
    pins += () if self.archive_tool is None else (self.archive_tool,)
    for pin in pins:
        if (
            pin.path.resolve() != pin.path
            or file_stamp(pin.path.lstat()) != pin.stamp
        ):
            raise RuntimeError("debug consumer LLVM tool changed")


def verify(self: DebugObjectOwnership) -> None:
    self._verify_inputs()
    if self.snapshot is None:
        return
    for path in self.snapshot.missing:
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        raise RuntimeError("debug consumer previously missing input appeared")
    for path, expected in self.expected.items():
        if path in self.absent:
            try:
                path.lstat()
            except FileNotFoundError:
                continue
            raise RuntimeError(
                "debug consumer admitted object changed or reappeared"
            )
        if file_stamp(path.lstat()) != expected:
            raise RuntimeError(
                "debug consumer admitted object changed or reappeared"
            )
    for path, expected in self.snapshot.retained:
        if file_stamp(path.lstat()) != expected:
            raise RuntimeError("debug consumer retained input changed")
    retained_paths = {path for path, _ in self.snapshot.retained}
    missing_paths = set(self.snapshot.missing)
    if any(
        archive not in retained_paths
        and archive not in missing_paths
        or archive in missing_paths
        and literal not in missing_paths
        for _, archive, _, literal in self.snapshot.archive_references
    ):
        raise RuntimeError(
            "debug consumer archive reference snapshot is incomplete"
        )
    missing_by_parent: defaultdict[Path, set[str]] = defaultdict(set)
    for missing_path in self.absent:
        missing_by_parent[missing_path.parent].add(missing_path.name)
    for path, identity, names in self.snapshot.directories:
        value = path.lstat()
        if (
            value.st_dev,
            value.st_ino,
            value.st_mode,
            getattr(value, "st_flags", 0),
        ) != identity:
            raise RuntimeError("debug consumer directory changed")
        missing = missing_by_parent.get(path, set())
        if frozenset(os.listdir(path)) != names - missing:
            raise RuntimeError("debug consumer namespace changed")

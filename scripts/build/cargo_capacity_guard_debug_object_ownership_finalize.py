"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
import os
from pathlib import Path
from types import MappingProxyType

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
)

from cargo_capacity_guard_debug_object_ownership_common import (
    ArchiveGroup, ArchiveReference, ConsumerSnapshot, ObjectGroup, _PROGRESS_LOGGER,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership


def finalize(
    self: DebugObjectOwnership,
    groups: Sequence[ObjectGroup],
    archive_groups: Sequence[ArchiveGroup],
    references: Sequence[Path],
    original: dict[Path, FileStamp],
    header_for: Callable[[Path, FileStamp], bytes],
    kinds: dict[Path, int | None],
    retained: dict[Path, FileStamp],
    progress: bool,
    needed_bytes: int,
    values: dict[Path, os.stat_result],
    directory_pins: tuple[tuple[Path, tuple[int, int, int, int], frozenset[str]], ...],
    archive_member_cache: dict[Path, tuple[FileStamp, frozenset[str]]],
    consumed: set[Path],
    consumed_archives: set[Path],
    missing: set[Path],
    archive_references: set[ArchiveReference],
) -> frozenset[Path]:
    admitted = tuple(
        (objects, indexes)
        for objects, indexes in groups
        if all(
            p not in consumed
            and not any(p == ref or p.is_relative_to(ref) for ref in references)
            and kinds[p] == 1
            for p in objects
        )
        and all(
            p not in consumed
            and not any(p == ref or p.is_relative_to(ref) for ref in references)
            for p in indexes
        )
    )
    admitted_archive_groups: list[ArchiveGroup] = []
    for archive_group in archive_groups:
        safe = True
        for archive in archive_group:
            if header_for(archive, original[archive])[:8] != b"!<arch>\n":
                raise RuntimeError("debug consumer candidate is not a full archive")
            self._archive_members(archive, original[archive], archive_member_cache)
            if (
                archive in consumed
                or archive in consumed_archives
                or any(
                    archive == ref or archive.is_relative_to(ref)
                    for ref in references
                )
            ):
                safe = False
        if safe:
            admitted_archive_groups.append(archive_group)
    admitted_archives = tuple(admitted_archive_groups)
    if progress:
        object_direct_rejections = sum(
            any(path in consumed for path in objects | indexes)
            for objects, indexes in groups
        )
        archive_direct_rejections = sum(
            any(path in consumed or path in consumed_archives for path in group)
            for group in archive_groups
        )
        _PROGRESS_LOGGER.info(
            "phase=consumer_filter state=complete object_groups=%d "
            "admitted_object_groups=%d direct_n_oso_object_groups=%d "
            "archive_groups=%d admitted_archive_groups=%d "
            "n_oso_archive_groups=%d reasons_may_overlap=true",
            len(groups),
            len(admitted),
            object_direct_rejections,
            len(archive_groups),
            len(admitted_archives),
            archive_direct_rejections,
        )
    eligible = frozenset(p for objects, _ in admitted for p in objects)
    eligible_archives = frozenset(
        p for archive_group in admitted_archives for p in archive_group
    )
    eligible_bytes = sum(
        values[next(iter(objects))].st_blocks * 512 for objects, _ in admitted
    )
    eligible_bytes += sum(
        values[next(iter(archive_group))].st_blocks * 512
        for archive_group in admitted_archives
    )
    if (not eligible and not eligible_archives) or eligible_bytes < needed_bytes:
        return frozenset()
    index_paths = frozenset(p for _, indexes in admitted for p in indexes)
    self.snapshot = ConsumerSnapshot(
        directory_pins,
        tuple(
            (p, s)
            for p, s in retained.items()
            if p not in eligible | index_paths | eligible_archives
        ),
        tuple((p, original[p]) for p in sorted(eligible)),
        tuple(sorted(missing)),
        admitted,
        tuple((p, original[p]) for p in sorted(index_paths)),
        tuple((p, original[p]) for p in sorted(eligible_archives)),
        admitted_archives,
        tuple(sorted(archive_references)),
    )
    self.expected = dict(
        self.snapshot.objects + self.snapshot.indexes + self.snapshot.archives
    )
    inode_alias_groups: defaultdict[tuple[int, int], set[Path]] = defaultdict(set)
    for path, stamp in self.expected.items():
        inode_alias_groups[stamp[:2]].add(path)
    self.expected_aliases = MappingProxyType(
        {inode: frozenset(paths) for inode, paths in inode_alias_groups.items()}
    )
    self.verify()
    return eligible | eligible_archives

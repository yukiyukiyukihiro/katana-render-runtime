"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
    SourcePin,
)

import cargo_capacity_guard_debug_object_ownership_lifecycle as lifecycle
import cargo_capacity_guard_debug_object_ownership_groups as group_checks
import cargo_capacity_guard_debug_object_ownership_capture as capture
import cargo_capacity_guard_debug_object_ownership_selection as selection
from cargo_capacity_guard_debug_object_ownership_factory import create_debug_object_ownership as create_debug_object_ownership
from cargo_capacity_guard_debug_object_ownership_common import (
    ArchiveGroup as ArchiveGroup, ArchiveMember as ArchiveMember,
    ArchiveReference as ArchiveReference, ConsumerSnapshot as ConsumerSnapshot,
    FileRows as FileRows, ObjectGroup as ObjectGroup,
    PROGRESS_LOGGER_NAME as PROGRESS_LOGGER_NAME, Query as Query,
    _PROGRESS_LOGGER as _PROGRESS_LOGGER, _debug_paths as _debug_paths, _header as _header,
    _macho_kind as _macho_kind, debug_object_paths as debug_object_paths,
    macho_kind as macho_kind,
)


class DebugObjectOwnership:
    def __init__(
        self,
        target: Path,
        tool: SourcePin,
        query: Query,
        input_check: Callable[[], None],
        finder: SourcePin | None = None,
        archive_tool: SourcePin | None = None,
        compact_query: Callable[[Sequence[Path]], Mapping[Path, tuple[str, ...]]] | None = None,
        compare_compact: bool = False,
    ) -> None:
        if compare_compact and compact_query is None:
            raise ValueError("compact diagnostic comparison requires compact records")
        self.target = target
        self.tool = tool
        self.query = query
        self.input_check = input_check
        self.finder = finder
        self.archive_tool = archive_tool
        self.compact_query = compact_query
        self.compare_compact = compare_compact
        self.snapshot: ConsumerSnapshot | None = None
        self.absent: set[Path] = set()
        self.expected: dict[Path, FileStamp] = {}
        self.expected_aliases: Mapping[tuple[int, int], frozenset[Path]] = (
            MappingProxyType({})
        )
        self.selected: frozenset[Path] | None = None

    def _verify_inputs(self) -> None:
        return lifecycle._verify_inputs(self)

    def verify(self) -> None:
        return lifecycle.verify(self)

    def _closed_groups(
        self,
        files: FileRows,
        candidates: frozenset[Path],
        groups: Sequence[ObjectGroup],
    ) -> tuple[ObjectGroup, ...]:
        return group_checks._closed_groups(self, files, candidates, groups)

    def _closed_archive_groups(
        self,
        files: FileRows,
        candidates: frozenset[Path],
        groups: Sequence[ArchiveGroup],
    ) -> tuple[ArchiveGroup, ...]:
        return group_checks._closed_archive_groups(self, files, candidates, groups)

    def _archive_members(
        self,
        path: Path,
        expected: FileStamp,
        cache: dict[Path, tuple[FileStamp, frozenset[str]]],
    ) -> frozenset[str]:
        return group_checks._archive_members(self, path, expected, cache)

    def capture(
        self,
        files: FileRows,
        references: Sequence[Path],
        candidates: frozenset[Path],
        needed_bytes: int = 0,
        groups: Sequence[ObjectGroup] = (),
    ) -> frozenset[Path]:
        return capture.capture(self, files, references, candidates, needed_bytes, groups)

    def capture_archives(
        self,
        files: FileRows,
        references: Sequence[Path],
        groups: Sequence[ArchiveGroup],
        needed_bytes: int = 0,
    ) -> frozenset[Path]:
        return capture.capture_archives(self, files, references, groups, needed_bytes)

    def _capture(
        self,
        files: FileRows,
        references: Sequence[Path],
        candidates: frozenset[Path],
        needed_bytes: int,
        groups: Sequence[ObjectGroup],
        archive_groups: Sequence[ArchiveGroup],
    ) -> frozenset[Path]:
        return capture._capture(self, files, references, candidates, needed_bytes, groups, archive_groups)

    def validate_selection(self, paths: frozenset[Path]) -> None:
        return selection.validate_selection(self, paths)

    def record_owned_unlink(
        self, path: Path, transition: FileStamp | None = None
    ) -> None:
        return selection.record_owned_unlink(self, path, transition)

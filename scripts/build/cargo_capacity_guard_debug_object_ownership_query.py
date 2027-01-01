"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
import stat

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
    file_stamp,
)

from cargo_capacity_guard_debug_object_ownership_common import (
    ArchiveReference, FileRows, _PROGRESS_BATCH_SIZE, _PROGRESS_LOGGER, _debug_paths,
    _debug_paths_from_names, _macho_kind as _macho_kind,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_debug_object_ownership import DebugObjectOwnership


def classify(
    files: FileRows,
    references: Sequence[Path],
    original: dict[Path, FileStamp],
    header_for: Callable[[Path, FileStamp], bytes],
    progress: bool,
    kinds: dict[Path, int | None],
    endpoints: set[Path],
    retained: dict[Path, FileStamp],
) -> None:
    classification_paths = sorted({p for p, _ in files} | set(references))
    classification_total = len(classification_paths)
    classification_processed = 0
    if progress:
        _PROGRESS_LOGGER.info(
            "phase=classify_headers state=start total=%d", classification_total
        )
    for path in classification_paths:
        value = path.lstat()
        if not stat.S_ISREG(value.st_mode) or path.resolve() != path:
            raise RuntimeError("debug consumer reference kind is unsupported")
        before = file_stamp(value)
        if path in original and before != original[path]:
            raise RuntimeError("debug consumer input changed before reading")
        retained[path] = before
        header = header_for(path, before)
        if path.suffix in {".rlib", ".a"}:
            if header[:8] != b"!<arch>\n":
                raise RuntimeError("debug consumer archive is not a full archive")
            retained[path] = before
        kind = _macho_kind(header)
        kinds[path] = kind
        if kind is not None and kind != 1:
            endpoints.add(path)
            retained[path] = before
        if before != file_stamp(path.lstat()):
            raise RuntimeError("debug consumer input changed while reading")
        if progress:
            classification_processed += 1
            if classification_processed % _PROGRESS_BATCH_SIZE == 0:
                _PROGRESS_LOGGER.info(
                    "phase=classify_headers state=progress processed=%d total=%d",
                    classification_processed,
                    classification_total,
                )
    if progress:
        _PROGRESS_LOGGER.info(
            "phase=classify_headers state=complete processed=%d total=%d",
            classification_processed,
            classification_total,
        )


def query(
    self: DebugObjectOwnership,
    endpoints: set[Path],
    archive_member_cache: dict[Path, tuple[FileStamp, frozenset[str]]],
    header_for: Callable[[Path, FileStamp], bytes],
    retained: dict[Path, FileStamp],
    progress: bool,
) -> tuple[set[Path], set[Path], set[Path], set[ArchiveReference]]:
    consumed: set[Path] = set()
    consumed_archives: set[Path] = set()
    missing: set[Path] = set()
    archive_references: set[ArchiveReference] = set()
    query_paths = sorted(endpoints)
    compact_records = self.compact_query(query_paths) if self.compact_query is not None else None
    if compact_records is not None and set(compact_records) != set(query_paths):
        raise RuntimeError("debug consumer compact Mach-O endpoint set differs")
    if progress:
        _PROGRESS_LOGGER.info(
            "phase=llvm_queries state=start total=%d", len(query_paths)
        )
    query_completed = 0
    for path in query_paths:
        if compact_records is not None and not self.compare_compact:
            direct, archives = _debug_paths_from_names(compact_records[path])
        else:
            raw = self.query([str(self.tool.path), "--symtab", str(path)])
            direct, archives = _debug_paths(raw)
            if compact_records is not None:
                compact_direct, compact_archives = _debug_paths_from_names(compact_records[path])
                if (compact_direct, compact_archives) != (direct, archives):
                    raise RuntimeError("debug consumer compact Mach-O differs from dsymutil")
        consumed.update(direct)
        for object_path in direct:
            try:
                stamp = file_stamp(object_path.lstat())
            except FileNotFoundError:
                missing.add(object_path)
                continue
            if object_path in retained and stamp != retained[object_path]:
                raise RuntimeError(
                    "debug consumer referenced object changed between queries"
                )
            retained[object_path] = stamp
        for archive, member, literal in archives:
            consumed_archives.add(archive)
            archive_references.add((path, archive, member, literal))
            try:
                before = file_stamp(archive.lstat())
            except FileNotFoundError:
                if not archive.is_relative_to(self.target):
                    raise RuntimeError(
                        "debug consumer missing archive is outside target"
                    ) from None
                if (
                    not literal.is_relative_to(self.target)
                    or ".." in literal.parts
                    or literal.resolve() != literal
                ):
                    raise RuntimeError(
                        "debug consumer missing archive literal is not canonical"
                    ) from None
                try:
                    literal.lstat()
                except FileNotFoundError:
                    # LLVMはarchive欠落時にmember名を含むliteral全体をopenするため、両方の不存在を固定する。
                    missing.update((archive, literal))
                    continue
                raise RuntimeError(
                    "debug consumer missing archive literal fallback exists"
                ) from None
            if archive in retained and before != retained[archive]:
                raise RuntimeError(
                    "debug consumer referenced archive changed between queries"
                )
            if header_for(archive, before)[:8] != b"!<arch>\n":
                raise RuntimeError(
                    "debug consumer referenced archive is not a full archive"
                )
            if self.archive_tool is not None:
                if member not in self._archive_members(
                    archive, before, archive_member_cache
                ):
                    raise RuntimeError(
                        "debug consumer referenced archive member is missing"
                    )
            if before != file_stamp(archive.lstat()):
                raise RuntimeError("debug consumer referenced archive changed")
            retained[archive] = before
        if progress:
            query_completed += 1
            if query_completed % 64 == 0:
                _PROGRESS_LOGGER.info(
                    "phase=llvm_queries state=progress processed=%d total=%d",
                    query_completed,
                    len(query_paths),
                )
    if progress:
        _PROGRESS_LOGGER.info(
            "phase=llvm_queries state=complete processed=%d total=%d",
            query_completed,
            len(query_paths),
        )
    return consumed, consumed_archives, missing, archive_references

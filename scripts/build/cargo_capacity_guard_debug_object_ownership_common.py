"""通常lock内で取得する、Mach-O debug map消費者の有限な保存証明。"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import hashlib
import logging
import os
from pathlib import Path
import re
import stat

from cargo_capacity_guard_build_script_ownership import (
    FileStamp,
    SourcePin,
    file_stamp,
    source_pin,
)

FileRows = Sequence[tuple[Path, os.stat_result]]
Query = Callable[[list[str]], str]
ObjectGroup = tuple[frozenset[Path], frozenset[Path]]
ArchiveGroup = frozenset[Path]
ArchiveMember = tuple[Path, str, Path]
ArchiveReference = tuple[Path, Path, str, Path]
PROGRESS_LOGGER_NAME = "krr.capacity.progress"
_PROGRESS_LOGGER = logging.getLogger(PROGRESS_LOGGER_NAME)
_PROGRESS_LOGGER.setLevel(logging.WARNING)
_PROGRESS_LOGGER.propagate = False
_PROGRESS_LOGGER.addHandler(logging.NullHandler())
_PROGRESS_BATCH_SIZE = 4096
_MACHO = {
    b"\xcf\xfa\xed\xfe": "<",
    b"\xce\xfa\xed\xfe": "<",
    b"\xfe\xed\xfa\xcf": ">",
    b"\xfe\xed\xfa\xce": ">",
}
_FAT = {
    b"\xca\xfe\xba\xbe",
    b"\xbe\xba\xfe\xca",
    b"\xca\xfe\xba\xbf",
    b"\xbf\xba\xfe\xca",
}


def _header(path: Path, length: int) -> bytes:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode):
            raise RuntimeError("debug consumer input is not a regular file")
        result = os.read(descriptor, length)
        if file_stamp(before) != file_stamp(os.fstat(descriptor)) or file_stamp(
            before
        ) != file_stamp(path.lstat()):
            raise RuntimeError("debug consumer input changed while reading header")
        return result
    finally:
        os.close(descriptor)


def _official_tool_pin(path: Path) -> SourcePin:
    before = path.lstat()
    if getattr(before, "st_flags", 0) == 0:
        return source_pin(path)
    # 公式finderと選択されたLLVMだけ、OSのSIP保護・透過圧縮をflag込みで固定する。
    allowed = getattr(stat, "SF_RESTRICTED", 0) | getattr(stat, "UF_COMPRESSED", 0)
    if (
        path.resolve() != path
        or path.name not in {"xcrun", "dsymutil", "ar"}
        or before.st_uid != 0
        or before.st_nlink != 1
        or before.st_mode & 0o022
        or getattr(before, "st_flags", 0) & ~allowed
    ):
        raise RuntimeError("debug consumer official tool flags are unsupported")
    return SourcePin(
        path,
        file_stamp(before),
        hashlib.sha256(_header(path, before.st_size)).hexdigest(),
    )


def macho_kind(path: Path) -> int | None:
    return _macho_kind(_header(path, 16))


def _macho_kind(header: bytes) -> int | None:
    if header[:4] in _FAT:
        raise RuntimeError("debug consumer universal Mach-O is unsupported")
    endian = _MACHO.get(header[:4])
    if endian is None:
        return None
    if len(header) != 16:
        raise RuntimeError("debug consumer Mach-O header is incomplete")
    return int.from_bytes(header[12:16], "little" if endian == "<" else "big")


def _debug_paths(raw: str) -> tuple[frozenset[Path], frozenset[ArchiveMember]]:
    if not raw.startswith(
        "----------------------------------------------------------------------\nSymbol table for:"
    ):
        raise RuntimeError("debug consumer symbol table framing differs")
    names = []
    for line in raw.splitlines():
        if re.search(r"\bN_OSO\b", line) is None:
            continue
        match = re.fullmatch(
            r"\[\s*\d+\]\s+[0-9a-f]+ 66 \(N_OSO\s*\)\s+"
            r"[0-9a-f]+\s+[0-9a-f]+\s+[0-9a-f]+ '([^'\n]+)'",
            line,
        )
        if match is None:
            raise RuntimeError("debug consumer N_OSO record is malformed")
        names.append(match[1])
    return _debug_paths_from_names(names)


def _debug_paths_from_names(names: Sequence[str]) -> tuple[frozenset[Path], frozenset[ArchiveMember]]:
    paths: set[Path] = set()
    archives: set[ArchiveMember] = set()
    for name in names:
        if not name or "\0" in name:
            raise RuntimeError("debug consumer N_OSO name is invalid")
        archive = re.fullmatch(r"(.+\.(?:rlib|a))\(([^()]+)\)", name)
        path = Path(archive[1] if archive else name)
        if not path.is_absolute() or ".." in path.parts:
            raise RuntimeError("debug consumer N_OSO path is not absolute")
        if path.resolve() != path:
            raise RuntimeError("debug consumer N_OSO path is an untracked alias")
        # 通常archiveのmemberは内部の実体を消費し、同名の外部objectへ読み替えない。
        if archive is None:
            paths.add(path)
        else:
            archives.add((path, archive[2], Path(name)))
    return frozenset(paths), frozenset(archives)


def debug_object_paths(raw: str) -> frozenset[Path]:
    return _debug_paths(raw)[0]


@dataclass(frozen=True)
class ConsumerSnapshot:
    directories: tuple[tuple[Path, tuple[int, int, int, int], frozenset[str]], ...]
    retained: tuple[tuple[Path, FileStamp], ...]
    objects: tuple[tuple[Path, FileStamp], ...]
    missing: tuple[Path, ...] = ()
    groups: tuple[ObjectGroup, ...] = ()
    indexes: tuple[tuple[Path, FileStamp], ...] = ()
    archives: tuple[tuple[Path, FileStamp], ...] = ()
    archive_groups: tuple[ArchiveGroup, ...] = ()
    archive_references: tuple[ArchiveReference, ...] = ()

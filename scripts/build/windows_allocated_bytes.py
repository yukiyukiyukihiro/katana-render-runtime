"""Windows の実ファイルハンドルから inode ごとの割り当て量を取得する。"""

from __future__ import annotations

import ctypes
import importlib
import os
from pathlib import Path
import stat
from typing import Protocol, cast


class _FileStandardInfo(ctypes.Structure):
    _fields_ = [
        ("allocation_size", ctypes.c_longlong),
        ("end_of_file", ctypes.c_longlong),
        ("number_of_links", ctypes.c_uint32),
        ("delete_pending", ctypes.c_ubyte),
        ("directory", ctypes.c_ubyte),
    ]


class _Query(Protocol):
    argtypes: object
    restype: object

    def __call__(self, handle: int, kind: int, buffer: object, size: int) -> int: ...


def _query() -> _Query:
    loader = getattr(ctypes, "WinDLL", None)
    if not callable(loader):
        raise OSError("Windows allocation query unavailable")
    kernel = loader("kernel32", use_last_error=True)
    query = cast(_Query, kernel.GetFileInformationByHandleEx)
    query.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    query.restype = ctypes.c_int
    return query


def _allocated(query: _Query, path: Path, expected: os.stat_result) -> int:
    # 同じハンドルで識別情報と割り当て量を取得する。パスは開き直さない。
    with path.open("rb") as stream:
        fd = stream.fileno()
        handle = importlib.import_module("msvcrt").get_osfhandle(fd)
        info = _FileStandardInfo()
        if not query(handle, 1, ctypes.byref(info), ctypes.sizeof(info)):
            raise OSError("FileStandardInfo unavailable")
        if info.directory or info.delete_pending or info.allocation_size < 0:
            raise OSError("invalid allocation")
        if not os.path.samestat(expected, os.fstat(fd)) or not os.path.samestat(expected, path.lstat()):
            raise OSError("file identity changed")
        return int(info.allocation_size)


def allocated_bytes(target: Path) -> int:
    query = _query()
    device = target.lstat().st_dev
    seen: set[tuple[int, int]] = set()

    def visit(path: Path) -> int:
        entry = path.lstat()
        if (entry.st_dev != device or not entry.st_ino or stat.S_ISLNK(entry.st_mode)
                or getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise OSError("invalid allocation path")
        if stat.S_ISDIR(entry.st_mode):
            total = sum(visit(child) for child in path.iterdir())
            if not os.path.samestat(entry, path.lstat()):
                raise OSError("directory identity changed")
            return total
        if not stat.S_ISREG(entry.st_mode):
            raise OSError("unknown file type")
        key = entry.st_dev, entry.st_ino
        if key in seen:
            return 0
        seen.add(key)
        return _allocated(query, path, entry)

    return visit(target)

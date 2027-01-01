from __future__ import annotations

import hashlib
import json
import os
from pathlib import PurePosixPath
import re
import tarfile
from typing import IO
import html_performance_observer_artifact as artifact


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate manifest key")
        result[key] = value
    return result


def _path(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("member path is not text")
    path = PurePosixPath(value)
    if (not value or "\\" in value or path.is_absolute() or path.as_posix() != value
            or any(part in ("", ".", "..") for part in path.parts)):
        raise ValueError("noncanonical member path")
    return value


def _sha(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("invalid SHA256")
    return value


def _manifest(data: bytes, expected: str) -> dict[str, tuple[str, int, int]]:
    if hashlib.sha256(data).hexdigest() != _sha(expected):
        raise ValueError("manifest SHA differs")
    value = json.loads(data, object_pairs_hook=_object)
    if (not isinstance(value, dict) or set(value) != {"schema", "files"}
            or value["schema"] != artifact._SCHEMA or not isinstance(value["files"], list)):
        raise ValueError("manifest schema differs")
    records: dict[str, tuple[str, int, int]] = {}
    for row in value["files"]:
        if not isinstance(row, dict) or set(row) != {"path", "sha256", "size", "mode"}:
            raise ValueError("manifest row differs")
        path = _path(row["path"])
        mode, size = row["mode"], row["size"]
        if (path == artifact._MANIFEST_NAME or path in records or type(size) is not int or size < 0
                or not isinstance(mode, str) or re.fullmatch(r"[0-7]{4}", mode) is None):
            raise ValueError("manifest row invalid")
        records[path] = (_sha(row["sha256"]), size, int(mode, 8))
    if not records or "headless_shell" not in records or artifact._LICENSE_NAME not in records:
        raise ValueError("required observer files missing")
    return records


def _members(archive: tarfile.TarFile) -> dict[str, tarfile.TarInfo]:
    result: dict[str, tarfile.TarInfo] = {}
    for item in archive.getmembers():
        name = _path(item.name)
        if (name in result or item.type not in (tarfile.REGTYPE, tarfile.AREGTYPE)
                or item.sparse is not None or item.linkname or item.devmajor or item.devminor
                or item.uid != 0 or item.gid != 0 or item.uname != "" or item.gname != "" or item.mtime != 0
                or set(item.pax_headers) - {"path"}
                or ("path" in item.pax_headers and item.pax_headers["path"] != name)):
            raise ValueError("archive member or metadata invalid")
        result[name] = item
    return result


def _write_member(root_fd: int, name: str, source: IO[bytes], mode: int) -> tuple[str, int]:
    parts = PurePosixPath(name).parts
    directory = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            try:
                os.mkdir(part, 0o755, dir_fd=directory)
            except FileExistsError:
                pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        descriptor = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=directory)
        with os.fdopen(descriptor, "wb") as target:
            digest = hashlib.sha256()
            count = 0
            while chunk := source.read(artifact._BUFFER_SIZE):
                target.write(chunk)
                digest.update(chunk)
                count += len(chunk)
            target.flush()
            os.fchmod(target.fileno(), mode)
            return digest.hexdigest(), count
    finally:
        os.close(directory)

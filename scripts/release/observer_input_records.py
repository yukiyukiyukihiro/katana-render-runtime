from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
from observer_archive_files import (
    FileRecord, StableInput, _BUFFER_SIZE, _SCHEMA, _open_relative, _read_stable,
    _relative_state, _state,
)


def _relative_path(value: str) -> str:
    normalized = value.strip()
    parts = normalized.split("/")
    if (
        not normalized
        or "\\" in normalized
        or normalized.startswith("/")
        or any(part in ("", "..") for part in parts)
    ):
        raise ValueError("runtime dependency path is not canonical and relative")
    canonical = "/".join(part for part in parts if part != ".")
    if not canonical:
        raise ValueError("runtime dependency path is empty after normalization")
    return canonical


def _runtime_paths(runtime_deps: bytes) -> list[str]:
    text = runtime_deps.decode("utf-8")
    values = [_relative_path(line) for line in text.splitlines()]
    if not values:
        raise ValueError("runtime dependency list is empty")
    return sorted(set(values))


def _verify_stable_input(expected: StableInput) -> None:
    _data, current = _read_stable(expected.path)
    if current != expected:
        raise ValueError("input changed after inventory")


def _hash_descriptor(descriptor: int) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    os.lseek(descriptor, 0, os.SEEK_SET)
    while chunk := os.read(descriptor, _BUFFER_SIZE):
        digest.update(chunk)
        size += len(chunk)
    return digest.hexdigest(), size


def _collect_file(root: Path, source_path: str, archive_path: str) -> FileRecord:
    descriptor = _open_relative(root, source_path)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("archive input is not a regular file")
        checksum, size = _hash_descriptor(descriptor)
        after = os.fstat(descriptor)
        current = _relative_state(root, source_path)
        if _state(before) != _state(after) or _state(after) != current:
            raise ValueError("archive input changed while hashing")
        return FileRecord(
            root=root,
            source_path=source_path,
            archive_path=archive_path,
            sha256=checksum,
            size=size,
            mode=stat.S_IMODE(before.st_mode),
            state=_state(before),
        )
    finally:
        os.close(descriptor)


def _verify_record(expected: FileRecord) -> None:
    current = _collect_file(expected.root, expected.source_path, expected.archive_path)
    if current != expected:
        raise ValueError("archive input changed after writing")


def _verify_inputs(runtime_deps: StableInput, records: list[FileRecord]) -> None:
    _verify_stable_input(runtime_deps)
    for record in records:
        _verify_record(record)


def _manifest_bytes(records: list[FileRecord]) -> bytes:
    value = {
        "schema": _SCHEMA,
        "files": [
            {
                "path": record.archive_path,
                "sha256": record.sha256,
                "size": record.size,
                "mode": f"{record.mode:04o}",
            }
            for record in records
        ],
    }
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "utf-8"
    )

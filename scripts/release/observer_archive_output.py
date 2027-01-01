from __future__ import annotations

from contextlib import ExitStack
import gzip
import hashlib
import io
import os
from pathlib import Path
import stat
import tarfile
from typing import BinaryIO
from observer_archive_files import (
    DigestingReader, FileRecord, StableInput, VerifiedOutput, _BUFFER_SIZE, _MANIFEST_NAME,
    _open_relative, _relative_state, _state,
)
from observer_input_records import _verify_inputs


def _tar_info(name: str, size: int, mode: int) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.size = size
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    return info


def _add_file(archive: tarfile.TarFile, record: FileRecord) -> None:
    descriptor = _open_relative(record.root, record.source_path)
    with os.fdopen(descriptor, "rb") as source:
        before = os.fstat(source.fileno())
        if _state(before) != record.state:
            raise ValueError("archive input changed after inventory")
        reader = DigestingReader(source)
        archive.addfile(
            _tar_info(record.archive_path, record.size, record.mode),
            reader,
        )
        after = os.fstat(source.fileno())
        current = _relative_state(record.root, record.source_path)
        if (
            _state(after) != record.state
            or current != record.state
            or reader.bytes_read != record.size
            or reader.digest.hexdigest() != record.sha256
        ):
            raise ValueError("archive input changed while archiving")


def _add_bytes(archive: tarfile.TarFile, name: str, value: bytes) -> None:
    archive.addfile(_tar_info(name, len(value), 0o444), io.BytesIO(value))


def _hash_stream(stream: BinaryIO) -> str:
    position = stream.tell()
    os.lseek(stream.fileno(), 0, os.SEEK_SET)
    digest = hashlib.sha256()
    while chunk := os.read(stream.fileno(), _BUFFER_SIZE):
        digest.update(chunk)
    stream.seek(position)
    return digest.hexdigest()


def _verify_output(
    path: Path,
    stream: BinaryIO,
    created_state: tuple[int, int, int, int, int, int],
) -> VerifiedOutput:
    stream.flush()
    os.fsync(stream.fileno())
    before = _state(os.fstat(stream.fileno()))
    checksum = _hash_stream(stream)
    after = _state(os.fstat(stream.fileno()))
    path_info = path.lstat()
    path_state = _state(path_info)
    if (
        not stat.S_ISREG(path_info.st_mode)
        or before[:2] != created_state[:2]
        or before != after
        or path_state != after
    ):
        raise ValueError("generated output identity changed")
    return VerifiedOutput(path, stream, checksum, after)


def _verify_output_identity(output: VerifiedOutput) -> None:
    path_info = output.path.lstat()
    if (
        not stat.S_ISREG(path_info.st_mode)
        or _state(path_info) != output.state
        or _state(os.fstat(output.stream.fileno())) != output.state
    ):
        raise ValueError("generated output changed before completion")


def _remove_owned_outputs(outputs: list[tuple[Path, tuple[int, int, int, int, int, int]]]) -> None:
    for path, created_state in outputs:
        try:
            if _state(path.lstat())[:2] == created_state[:2]:
                path.unlink()
        except FileNotFoundError:
            continue


def _write_outputs(
    archive_path: Path,
    manifest_path: Path,
    runtime_deps: StableInput,
    records: list[FileRecord],
    manifest: bytes,
) -> tuple[str, str]:
    created: list[tuple[Path, tuple[int, int, int, int, int, int]]] = []
    try:
        with ExitStack() as stack:
            streams: list[BinaryIO] = []
            for path in (archive_path, manifest_path):
                descriptor = os.open(
                    path,
                    os.O_RDWR | os.O_CREAT | os.O_EXCL,
                    0o644,
                )
                created.append((path, _state(os.fstat(descriptor))))
                streams.append(stack.enter_context(os.fdopen(descriptor, "w+b")))
            archive_stream, manifest_stream = streams
            manifest_stream.write(manifest)
            manifest_stream.flush()
            with gzip.GzipFile(
                filename="",
                mode="wb",
                fileobj=archive_stream,
                mtime=0,
            ) as compressed:
                with tarfile.open(
                    fileobj=compressed,
                    mode="w",
                    format=tarfile.PAX_FORMAT,
                ) as archive:
                    for record in records:
                        _add_file(archive, record)
                    _add_bytes(archive, _MANIFEST_NAME, manifest)
            archive_output = _verify_output(archive_path, archive_stream, created[0][1])
            manifest_output = _verify_output(manifest_path, manifest_stream, created[1][1])
            _verify_inputs(runtime_deps, records)
            _verify_output_identity(archive_output)
            _verify_output_identity(manifest_output)
            return archive_output.sha256, manifest_output.sha256
    except BaseException:
        _remove_owned_outputs(created)
        raise

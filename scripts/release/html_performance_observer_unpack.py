"""Validate and unpack a pinned HTML observer archive into a new directory."""
from __future__ import annotations
import observer_archive_members

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
import html_performance_observer_artifact as artifact
from observer_archive_members import _write_member as _write_member
from observer_archive_members import _manifest, _members, _sha


def _verify_inventory(root_fd: int, records: dict[str, tuple[str, int, int]]) -> None:
    directories: set[str] = set()
    for name in records:
        parts = PurePosixPath(name).parts
        directories.update("/".join(parts[:index]) for index in range(1, len(parts)))
    seen_files: set[str] = set()
    seen_directories: set[str] = set()

    def visit(directory_fd: int, prefix: str) -> None:
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                relative = f"{prefix}/{entry.name}" if prefix else entry.name
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode) and relative in directories:
                    seen_directories.add(relative)
                    child = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                    dir_fd=directory_fd)
                    try:
                        visit(child, relative)
                    finally:
                        os.close(child)
                elif stat.S_ISREG(info.st_mode) and relative in records:
                    seen_files.add(relative)
                else:
                    raise ValueError("unexpected extracted member")

    visit(root_fd, "")
    if seen_files != set(records) or seen_directories != directories:
        raise ValueError("extracted inventory differs")


def unpack(archive_path: Path, expected_archive: str, expected_manifest: str,
           expected_executable: str, destination: Path) -> int:
    if (not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY")
            or not hasattr(os, "fchmod") or os.open not in os.supports_dir_fd
            or os.mkdir not in os.supports_dir_fd):
        raise RuntimeError("secure relative file access is unavailable")
    artifact._canonical_file(archive_path)
    _sha(expected_archive)
    _sha(expected_manifest)
    _sha(expected_executable)
    if (not destination.is_absolute() or destination.parent.resolve(strict=True) != destination.parent
            or destination.resolve(strict=False) != destination or not destination.parent.is_dir()):
        raise ValueError("destination is not canonical")
    descriptor = os.open(archive_path, os.O_RDONLY | os.O_NOFOLLOW)
    created: tuple[int, int] | None = None
    with os.fdopen(descriptor, "rb") as stream:
        before = artifact._state(os.fstat(stream.fileno()))
        checksum, _ = artifact._hash_descriptor(stream.fileno())
        if checksum != expected_archive or artifact._state(archive_path.lstat()) != before:
            raise ValueError("archive identity differs")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as archive:
            members = _members(archive)
            manifest = members.get(artifact._MANIFEST_NAME)
            if manifest is None or manifest.mode != 0o444:
                raise ValueError("manifest member missing")
            manifest_file = archive.extractfile(manifest)
            if manifest_file is None:
                raise ValueError("manifest bytes missing")
            with manifest_file:
                records = _manifest(manifest_file.read(), expected_manifest)
            if set(members) != set(records) | {artifact._MANIFEST_NAME}:
                raise ValueError("archive inventory differs")
            executable = records["headless_shell"]
            if executable[0] != expected_executable or not executable[2] & 0o111:
                raise ValueError("observer executable differs")
            for name, (_, size, mode) in records.items():
                item = members[name]
                if item.size != size or item.mode != mode:
                    raise ValueError("archive member metadata differs")
            os.mkdir(destination, 0o700)
            root_stat = destination.lstat()
            created = (root_stat.st_dev, root_stat.st_ino)
            root_fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                opened = os.fstat(root_fd)
                if (opened.st_dev, opened.st_ino) != created:
                    raise ValueError("destination changed before extraction")
                for name, (digest, size, mode) in records.items():
                    data = archive.extractfile(members[name])
                    if data is None:
                        raise ValueError("archive member bytes missing")
                    with data:
                        actual, count = observer_archive_members._write_member(root_fd, name, data, mode)
                    if actual != digest or count != size:
                        raise ValueError("archive member digest differs")
                for name, (digest, size, mode) in records.items():
                    descriptor = artifact._open_relative(destination, name)
                    try:
                        before_file = os.fstat(descriptor)
                        actual, count = artifact._hash_descriptor(descriptor)
                        after_file = os.fstat(descriptor)
                        if (not stat.S_ISREG(before_file.st_mode)
                                or stat.S_IMODE(before_file.st_mode) != mode
                                or artifact._state(before_file) != artifact._state(after_file)
                                or artifact._relative_state(destination, name) != artifact._state(after_file)
                                or actual != digest or count != size):
                            raise ValueError("extracted member changed")
                    finally:
                        os.close(descriptor)
                _verify_inventory(root_fd, records)
            finally:
                os.close(root_fd)
        final_digest, _ = artifact._hash_descriptor(stream.fileno())
        if (final_digest != expected_archive or artifact._state(os.fstat(stream.fileno())) != before
                or artifact._state(archive_path.lstat()) != before):
            raise ValueError("archive changed during extraction")
        current = destination.lstat()
        if created != (current.st_dev, current.st_ino) or not stat.S_ISDIR(current.st_mode):
            raise ValueError("destination changed during extraction")
        return len(records)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--executable-sha256", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        count = unpack(args.archive, args.archive_sha256, args.manifest_sha256,
                       args.executable_sha256, args.output_dir)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, tarfile.TarError):
        print("observer archive extraction failed", file=sys.stderr)
        return 1
    print(json.dumps({"fileCount": count}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

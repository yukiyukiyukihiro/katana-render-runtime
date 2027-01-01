from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from typing import cast
from native_coverage_dependency_tree import (
    LocalCoverageContextError as LocalCoverageContextError,
    _file_identity as _file_identity,
    _internal_file_symlink_entry,
)
from coverage_host_files import _canonical, _sha256


def _cargo_metadata_commands(repo: Path, host: str) -> list[tuple[str, list[str]]]:
    common = ["cargo", "metadata", "--locked", "--offline", "--format-version", "1",
              "--filter-platform", host, "--manifest-path"]
    return [
        ("root", [*common, str(repo / "Cargo.toml"), "--all-features"]),
        ("performance-baseline", [*common,
                                   str(repo / "scripts/html/performance-harness/Cargo.toml"),
                                   "--no-default-features", "--features", "baseline"]),
        ("performance-candidate", [*common,
                                    str(repo / "scripts/html/performance-harness/Cargo.toml"),
                                    "--no-default-features", "--features", "candidate"]),
    ]


def _dependency_tree_digest(root: Path) -> tuple[str, int, int]:
    """Hash package files and safe internal regular-file symlinks."""
    root = root.resolve(strict=True)
    directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    try:
        root_fd = os.open(root, directory_flags | nofollow)
    except OSError as error:
        raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
    entries: list[dict[str, object]] = []
    symlink_targets: list[str] = []
    total_bytes = 0

    def visit(directory_fd: int, relative: str) -> None:
        nonlocal total_bytes
        before_directory = os.fstat(directory_fd)
        scan_fd = -1
        try:
            scan_fd = os.dup(directory_fd)
            with os.scandir(scan_fd) as iterator:
                children = sorted(iterator, key=lambda item: os.fsencode(item.name))
        except OSError as error:
            raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
        finally:
            if scan_fd >= 0:
                os.close(scan_fd)
        for child in children:
            name = child.name
            child_relative = f"{relative}/{name}" if relative else name
            try:
                before = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            except OSError as error:
                raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
            if stat.S_ISLNK(before.st_mode):
                entry, target = _internal_file_symlink_entry(
                    root, directory_fd, name, child_relative, before
                )
                entries.append(entry)
                symlink_targets.append(target)
                continue
            if stat.S_ISDIR(before.st_mode):
                entries.append({"path": child_relative, "type": "directory"})
                try:
                    child_fd = os.open(name, directory_flags | nofollow, dir_fd=directory_fd)
                except OSError as error:
                    raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
                try:
                    if _file_identity(os.fstat(child_fd)) != _file_identity(before):
                        raise LocalCoverageContextError("cargo_dependency_source_changed")
                    visit(child_fd, child_relative)
                    if _file_identity(os.fstat(child_fd)) != _file_identity(before):
                        raise LocalCoverageContextError("cargo_dependency_source_changed")
                finally:
                    os.close(child_fd)
                continue
            if not stat.S_ISREG(before.st_mode):
                raise LocalCoverageContextError("cargo_dependency_source_unsupported_file")
            try:
                file_fd = os.open(name, os.O_RDONLY | nofollow, dir_fd=directory_fd)
            except OSError as error:
                raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
            try:
                opened = os.fstat(file_fd)
                if _file_identity(opened) != _file_identity(before):
                    raise LocalCoverageContextError("cargo_dependency_source_changed")
                with os.fdopen(os.dup(file_fd), "rb") as source:
                    digest = hashlib.file_digest(source, "sha256").hexdigest()
                after = os.fstat(file_fd)
                if _file_identity(after) != _file_identity(opened):
                    raise LocalCoverageContextError("cargo_dependency_source_changed")
                entries.append({"path": child_relative, "type": "file", "size": opened.st_size,
                                "sha256": digest})
                total_bytes += opened.st_size
            except OSError as error:
                raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
            finally:
                os.close(file_fd)
        if _file_identity(os.fstat(directory_fd)) != _file_identity(before_directory):
            raise LocalCoverageContextError("cargo_dependency_source_changed")

    try:
        visit(root_fd, "")
    finally:
        os.close(root_fd)
    if not entries:
        raise LocalCoverageContextError("cargo_dependency_source_unavailable")
    entries.sort(key=lambda item: cast(str, item["path"]))
    regular_files = {
        cast(str, entry["path"]) for entry in entries if entry["type"] == "file"
    }
    if any(target not in regular_files for target in symlink_targets):
        raise LocalCoverageContextError("cargo_dependency_source_changed")
    return _sha256(_canonical(entries)), len(entries), total_bytes

from __future__ import annotations

import hashlib
import subprocess
import tarfile
import tomllib
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import TypedDict


ROOT = Path(__file__).resolve().parents[2]


ASSET_CRATE = "katana-render-runtime-assets"


RUNTIME_CRATE = "katana-render-runtime"


REGISTRY_SOURCE = "registry+https://github.com/rust-lang/crates.io-index"


CommandRunner = Callable[
    ..., subprocess.CompletedProcess[bytes] | subprocess.CompletedProcess[str]
]


class VendorManifest(TypedDict):
    files: dict[str, str]
    package: str


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _safe_relative_path(path: PurePosixPath, original: str) -> None:
    if (
        path.is_absolute()
        or ".." in path.parts
        or not path.parts
        or "\\" in original
        or any(":" in part for part in path.parts)
    ):
        raise ValueError(f"unsafe asset archive path: {original}")


def _safe_archive_path(name: str, crate_dir: str) -> PurePosixPath:
    path = PurePosixPath(name)
    _safe_relative_path(path, name)
    if path.parts[0] != crate_dir:
        raise ValueError(f"unsafe asset archive path: {name}")
    return path


def asset_archive_members(archive: Path, version: str) -> dict[str, bytes]:
    return _crate_archive_members(archive, ASSET_CRATE, version)


def _crate_archive_members(archive: Path, crate: str, version: str) -> dict[str, bytes]:
    """展開時に危険な経路や特殊ファイルを含まない通常ファイルだけを読む。"""
    crate_dir = f"{crate}-{version}"
    files: dict[str, bytes] = {}
    with tarfile.open(archive, mode="r:gz") as tar:
        for member in tar.getmembers():
            path = _safe_archive_path(member.name, crate_dir)
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError(f"unsupported asset archive member type: {member.name}")
            if len(path.parts) == 1:
                raise ValueError(
                    f"asset archive member lacks a package-relative path: {member.name}"
                )
            relative = PurePosixPath(*path.parts[1:]).as_posix()
            if relative in files:
                raise ValueError(f"duplicate asset archive path: {relative}")
            source = tar.extractfile(member)
            if source is None:
                raise ValueError(f"could not read asset archive member: {member.name}")
            files[relative] = source.read()
    if not files:
        raise ValueError("asset archive contains no regular files")
    file_paths = set(files)
    for relative in file_paths:
        parts = PurePosixPath(relative).parts
        conflicts = (
            PurePosixPath(*parts[:index]).as_posix() in file_paths
            for index in range(1, len(parts))
        )
        if any(conflicts):
            raise ValueError(f"conflicting asset archive file paths: {relative}")
    return files


def verify_asset_lock_entry(lock_path: Path, archive: Path, version: str) -> str:
    """パッケージ済みロックが同じ公開アーカイブを固定していることを確認する。"""

    lock = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    entries = [
        package
        for package in lock.get("package", [])
        if package.get("name") == ASSET_CRATE and package.get("version") == version
    ]
    if len(entries) != 1:
        raise ValueError(f"expected one {ASSET_CRATE} {version} entry in {lock_path}")
    entry = entries[0]
    if entry.get("source") != REGISTRY_SOURCE:
        raise ValueError(f"{ASSET_CRATE} lock entry must use the crates.io registry source")
    archive_sha = sha256_bytes(archive.read_bytes())
    if entry.get("checksum") != archive_sha:
        raise ValueError(
            f"{ASSET_CRATE} Cargo.lock checksum does not match packaged archive: "
            f"expected {entry.get('checksum')}, actual {archive_sha}"
        )
    return archive_sha

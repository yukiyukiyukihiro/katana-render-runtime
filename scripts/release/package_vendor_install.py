from __future__ import annotations

import json
import shlex
import tomllib
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from package_archive_members import (
    ROOT, VendorManifest, _safe_relative_path, asset_archive_members, sha256_bytes,
)


def _read_owned_vendor_manifest(destination: Path) -> VendorManifest | None:
    if not destination.exists():
        return None
    if destination.is_symlink() or not destination.is_dir():
        raise ValueError(f"asset vendor destination is not a regular directory: {destination}")
    manifest_path = destination / ".cargo-checksum.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError(f"refusing to replace unowned vendor directory: {destination}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"invalid existing vendor checksum manifest: {manifest_path}") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
        raise ValueError(f"invalid existing vendor checksum manifest: {manifest_path}")
    if not isinstance(manifest.get("package"), str):
        raise ValueError(f"invalid existing vendor checksum manifest: {manifest_path}")

    expected_files = set(manifest["files"])
    if any(not isinstance(relative, str) for relative in expected_files):
        raise ValueError(f"invalid existing vendor checksum manifest: {manifest_path}")
    actual_files: set[str] = set()
    for path in destination.rglob("*"):
        relative = path.relative_to(destination).as_posix()
        if path.is_symlink():
            raise ValueError(f"refusing to replace vendor directory containing symlink: {path}")
        if path.is_file() and relative != ".cargo-checksum.json":
            actual_files.add(relative)
        elif not path.is_file() and not path.is_dir():
            raise ValueError(f"unsupported file in existing vendor directory: {path}")
    if actual_files != expected_files:
        raise ValueError(
            "existing vendor directory has files outside its checksum manifest: "
            f"{destination}"
        )
    checked_files: dict[str, str] = {}
    for relative, expected in manifest["files"].items():
        relative_path = PurePosixPath(relative)
        try:
            _safe_relative_path(relative_path, relative)
        except ValueError as error:
            raise ValueError(f"unsafe existing vendor manifest path: {relative}") from error
        path = destination.joinpath(*relative_path.parts)
        if not isinstance(expected, str) or sha256_bytes(path.read_bytes()) != expected:
            raise ValueError(f"existing vendor file does not match its checksum manifest: {path}")
        checked_files[relative] = expected
    return {"files": checked_files, "package": manifest["package"]}


def stage_asset_archive(archive: Path, destination: Path, version: str) -> str:
    """Cargoのdirectory source向けに公開アーカイブのバイト列をそのまま配置する。"""

    archive_sha = sha256_bytes(archive.read_bytes())
    files = asset_archive_members(archive, version)
    old_manifest = _read_owned_vendor_manifest(destination)
    if old_manifest is not None:
        for relative in old_manifest["files"]:
            path = destination.joinpath(*PurePosixPath(relative).parts)
            path.unlink()
        (destination / ".cargo-checksum.json").unlink()

    destination.mkdir(parents=True, exist_ok=True)
    file_checksums: dict[str, str] = {}
    for relative, content in files.items():
        path = destination.joinpath(*PurePosixPath(relative).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        file_checksums[relative] = sha256_bytes(content)
    manifest = {"files": file_checksums, "package": archive_sha}
    (destination / ".cargo-checksum.json").write_text(
        json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8"
    )
    return archive_sha


def parse_cargo_command(value: str) -> list[str]:
    if "\0" in value:
        raise ValueError("--cargo must not contain a NUL byte")
    try:
        command = shlex.split(value, posix=True)
    except ValueError as error:
        raise ValueError(f"invalid --cargo command: {error}") from error
    if not command:
        raise ValueError("--cargo must not be empty")
    return command


def packaged_test_command(
    cargo: Sequence[str], manifest: Path, vendor: Path, test_threads: int, target: Path,
) -> list[str]:
    workspace = tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))
    debug = workspace.get("profile", {}).get("dev", {}).get("debug", 2)
    return [
        *cargo,
        "nextest",
        "run",
        "--manifest-path",
        str(manifest),
        "--target-dir",
        str(target),
        "--lib",
        "--locked",
        "--offline",
        "--config",
        "profile.dev.debug=" + json.dumps(debug),
        "--config",
        'source.crates-io.replace-with="packaged-runtime-test-vendor"',
        "--config",
        "source.packaged-runtime-test-vendor.directory=" + json.dumps(str(vendor)),
        "--no-fail-fast",
        "--retries",
        "0",
        "--test-threads",
        str(test_threads),
    ]

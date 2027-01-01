from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from collections.abc import Mapping

from capacity_policy import SWIFTPM_COVERAGE_TARGETS, SWIFTPM_RELEASE_LIBRARIES
from capacity_values import _object


def _stat_identity(value: os.stat_result) -> tuple[int, ...]:
    return (
        value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
        value.st_mtime_ns, value.st_ctime_ns, getattr(value, "st_blocks", -1),
    )


def _path_has_no_symlink_components(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return False
    cursor = root
    if cursor.is_symlink():
        return False
    for part in relative.parts:
        cursor /= part
        if cursor.is_symlink():
            return False
    return True


def _swiftpm_alias_producer_is_pinned(path: Path, target: Path, cargo_root: Path, package: str) -> bool:
    build = cargo_root / "debug" / "build" / package
    swift_root = path.parent
    output = build / "output"
    marker = swift_root / ".buildSystem_release"
    manifest = swift_root / "manifest.pif"
    workspace_state = swift_root / "workspace-state.json"
    expected_link = f"cargo:rustc-link-search=native={path}"
    if not all(_path_has_no_symlink_components(item, target) for item in (cargo_root, build, swift_root)):
        return False
    try:
        output_stat = output.lstat()
        marker_stat = marker.lstat()
        manifest_stat = manifest.lstat()
        workspace_stat = workspace_state.lstat()
        if not all(stat.S_ISREG(value.st_mode) for value in
                   (output_stat, marker_stat, manifest_stat, workspace_stat)):
            return False
        if marker.read_bytes() != b"swiftbuild" or manifest_stat.st_size == 0:
            return False
        state = json.loads(workspace_state.read_text(encoding="utf-8"))
        state_object = _object(state, "SwiftPM workspace state object")
        state_value = _object(state_object.get("object"), "SwiftPM workspace state")
        if (state_object.get("version") != 7
                or not all(isinstance(state_value.get(key), list)
                           for key in ("artifacts", "dependencies", "prebuilts"))):
            return False
        lines = output.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RuntimeError):
        return False
    crate = package.rsplit("-", 1)[0]
    library = SWIFTPM_RELEASE_LIBRARIES.get(crate)
    return library is not None and expected_link in lines and f"cargo:rustc-link-lib=static={library}" in lines


def _swiftpm_release_alias_stat(path: Path, target: Path) -> os.stat_result | None:
    try:
        canonical_target = target.resolve(strict=True)
        canonical_path = path.parent.resolve(strict=True) / path.name
        relative = canonical_path.relative_to(canonical_target)
        cargo_root = canonical_target
        parts = relative.parts
        if parts and parts[0] in SWIFTPM_COVERAGE_TARGETS:
            cargo_root /= parts[0]
            parts = parts[1:]
        if (len(parts) != 6 or parts[0] != "debug" or parts[1] != "build"
                or re.fullmatch(r"(apple-cf|coretext-rs)-[a-f0-9]{16}", parts[2]) is None
                or parts[3:] != ("out", "swift-build", "release")):
            return None
        value = canonical_path.lstat()
        link_text = os.readlink(canonical_path)
        if not stat.S_ISLNK(value.st_mode) or link_text != "out/Products/Release":
            return None
        swift_root = canonical_path.parent
        expected = swift_root / "out" / "Products" / "Release"
        if (not _path_has_no_symlink_components(swift_root, canonical_target)
                or not _path_has_no_symlink_components(expected, canonical_target)
                or not expected.is_dir() or (canonical_path.parent / link_text).resolve(strict=True) != expected):
            return None
        if not _swiftpm_alias_producer_is_pinned(canonical_path, canonical_target, cargo_root, parts[2]):
            return None
        after = canonical_path.lstat()
        if _stat_identity(value) != _stat_identity(after):
            return None
        return after
    except (OSError, ValueError, RuntimeError):
        return None


def _unique_inode_bytes(value: os.stat_result, seen: set[tuple[int, int]]) -> int | None:
    if not hasattr(value, "st_blocks"):
        return None
    identity = (value.st_dev, value.st_ino)
    if identity in seen:
        return 0
    seen.add(identity)
    return value.st_blocks * 512


def _target_entry_bytes(
    path: Path,
    target: Path,
    seen: set[tuple[int, int]],
    aliases: dict[Path, tuple[int, ...]],
) -> int | None:
    value = path.lstat()
    if stat.S_ISLNK(value.st_mode):
        alias = _swiftpm_release_alias_stat(path, target)
        if alias is not None:
            aliases[path] = _stat_identity(alias)
        return _unique_inode_bytes(alias or value, seen)
    if not stat.S_ISREG(value.st_mode):
        return 0
    return _unique_inode_bytes(value, seen)


def _verify_swiftpm_aliases(aliases: Mapping[Path, tuple[int, ...]], target: Path) -> None:
    for path, stamp in aliases.items():
        current = _swiftpm_release_alias_stat(path, target)
        if current is None or _stat_identity(current) != stamp:
            raise RuntimeError("SwiftPM release alias changed during capacity measurement")


def size_bytes(target: Path) -> int | None:
    if not target.exists():
        return 0
    seen: set[tuple[int, int]] = set()
    aliases: dict[Path, tuple[int, ...]] = {}
    total = 0
    for path in target.rglob("*"):
        entry_bytes = _target_entry_bytes(path, target, seen, aliases)
        if entry_bytes is None:
            return None
        total += entry_bytes
    _verify_swiftpm_aliases(aliases, target)
    return total

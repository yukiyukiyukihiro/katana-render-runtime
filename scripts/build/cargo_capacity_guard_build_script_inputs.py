from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import stat


FileStamp = tuple[int, int, int, int, int, int, int, int]


def file_stamp(value: os.stat_result) -> FileStamp:
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns, getattr(value, "st_flags", 0))


@dataclass(frozen=True)
class SourcePin:
    path: Path
    stamp: FileStamp
    sha256: str


def source_pin(path: Path) -> SourcePin:
    if not path.is_absolute() or path.resolve() != path:
        raise RuntimeError("build-script source path is not canonical")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or getattr(before, "st_flags", 0) != 0:
            raise RuntimeError("build-script source kind or flags are unsupported")
        with os.fdopen(os.dup(descriptor), "rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        after = os.fstat(descriptor)
        if file_stamp(before) != file_stamp(after) or file_stamp(after) != file_stamp(path.lstat()):
            raise RuntimeError("build-script source changed while reading")
        return SourcePin(path, file_stamp(after), digest)
    finally:
        os.close(descriptor)


@dataclass(frozen=True)
class BuildScriptOwner:
    package_id: str
    package_name: str
    manifest: SourcePin
    source: SourcePin


@dataclass(frozen=True)
class BuildScriptOwnership:
    root: Path
    target: Path
    profile: Path
    owners: tuple[BuildScriptOwner, ...]
    verify: Callable[[], None]


def build_script_ownership(
    root: Path, target: Path, metadata: Mapping[str, object], input_check: Callable[[], None],
) -> BuildScriptOwnership:
    # 既存selectorと同じ完全graph・canonical hostの検証を再利用する。
    from cargo_capacity_guard import _array, _object, _text, selected_package_incremental_prefixes

    input_check()
    selected_package_incremental_prefixes(root, metadata)
    if (target != root / "target" or root.resolve() != root or target.resolve() != target
            or metadata.get("target_directory") != str(target)
            or metadata.get("build_directory", str(target)) != str(target)):
        raise RuntimeError("build-script ownership requires the canonical host target")
    packages = {_text(_object(item, "package")["id"], "package id"): _object(item, "package")
                for item in _array(metadata["packages"], "packages")}
    edges = {_text(_object(item, "node")["id"], "node id"):
             [_text(_object(dep, "dependency")["pkg"], "dependency id")
              for dep in _array(_object(item, "node")["deps"], "dependencies")]
             for item in _array(_object(metadata["resolve"], "resolve")["nodes"], "nodes")}
    pending = [identity for identity, package in packages.items()
               if package.get("manifest_path") == str(root / "crates/kdr-linter/Cargo.toml")]
    closure: set[str] = set()
    while pending:
        identity = pending.pop()
        if identity not in closure:
            closure.add(identity)
            pending.extend(edges[identity])
    owners = []
    for identity in sorted(set(packages) - closure):
        package = packages[identity]
        scripts = [_object(item, "target") for item in _array(package["targets"], "targets")
                   if _object(item, "target").get("kind") == ["custom-build"]]
        if not scripts:
            continue
        name = _text(package["name"], "package name")
        if len(scripts) != 1 or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", name) is None:
            raise RuntimeError("build-script package ownership is ambiguous")
        manifest = Path(_text(package["manifest_path"], "manifest path"))
        source = Path(_text(scripts[0]["src_path"], "custom-build source"))
        if not source.is_relative_to(manifest.parent):
            raise RuntimeError("build-script source escapes its package")
        owners.append(BuildScriptOwner(identity, name, source_pin(manifest), source_pin(source)))
    pinned = tuple(owners)

    def verify() -> None:
        input_check()
        for owner in pinned:
            if source_pin(owner.manifest.path) != owner.manifest or source_pin(owner.source.path) != owner.source:
                raise RuntimeError("build-script owner source inputs changed")

    verify()
    return BuildScriptOwnership(root, target, target / "debug", pinned, verify)

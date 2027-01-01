from __future__ import annotations
import cargo_capacity_guard_build_script_ownership

import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
from typing import Literal
from cargo_capacity_guard_build_script_ownership import SourcePin
from cargo_capacity_guard_selected_cache_types import _BINARY_KINDS, _KNOWN_KINDS, _LIBRARY_KINDS


def _tool_pin(
    executable: str, args: tuple[str, ...], role: Literal["cargo", "rustc"] | None = None,
    working_directory: Path | None = None,
) -> tuple[Path, SourcePin, str]:
    invocation = Path(executable)
    if not invocation.is_absolute():
        resolved = shutil.which(executable)
        if resolved is None:
            raise RuntimeError(f"selected cache tool is unavailable: {executable}")
        invocation = Path(resolved)
    if not invocation.is_absolute():
        raise RuntimeError(f"selected cache tool invocation is not absolute: {executable}")
    path = invocation.resolve(strict=True)
    pin = cargo_capacity_guard_build_script_ownership.source_pin(path)
    expected = role or ("rustc" if invocation.name.startswith("rustc") else "cargo")
    try:
        result = subprocess.run([str(invocation), *args], text=True, capture_output=True,
                                cwd=working_directory, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"selected cache tool version is unavailable: {path.name}") from error
    if result.returncode != 0:
        raise RuntimeError(f"selected cache tool version is unavailable: {path.name}")
    version = result.stdout.strip()
    if not version or not version.splitlines()[0].startswith(f"{expected} "):
        raise RuntimeError(f"selected cache tool version has unexpected identity: {expected}")
    return invocation, pin, version


def _classify_target(target: dict[str, object]) -> tuple[str, Literal["library", "binary"]] | None:
    from cargo_capacity_guard import _array, _text

    kinds = [_text(kind, "selected target kind") for kind in _array(target.get("kind"), "selected target kinds")]
    if not kinds or not set(kinds).issubset(_KNOWN_KINDS):
        raise RuntimeError("selected target kinds are incomplete or unknown")
    name = _text(target.get("name"), "selected target name")
    if re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", name) is None:
        raise RuntimeError("selected target name is invalid")
    prefix = name.replace("-", "_") + "-"
    if "custom-build" in kinds:
        return None
    if set(kinds).issubset(_LIBRARY_KINDS):
        return prefix, "library"
    if set(kinds).issubset(_BINARY_KINDS):
        return prefix, "binary"
    return None


def binary_cache_members(session_fd: int, names: list[str]) -> bool:
    """Accept finalized binary sessions, including a graph-less residual leaf pair."""
    from cargo_capacity_guard_lock import INCREMENTAL_INDEX_NAMES, _known_session_members
    if len(names) != len(set(names)) or "work-products.bin" not in names or "metadata.rmeta" in names:
        return False
    indexes = INCREMENTAL_INDEX_NAMES.intersection(names)
    if "dep-graph.bin" in indexes:
        if indexes != INCREMENTAL_INDEX_NAMES or not _known_session_members(session_fd, names, True, False):
            return False
    elif indexes != {"query-cache.bin", "work-products.bin"}:
        return False
    else:
        # A partial purge may leave query-cache and work-products without rmeta.
        for name in names:
            if name not in {"query-cache.bin", "work-products.bin"} and Path(name).suffix != ".o":
                return False
            try:
                value = os.stat(name, dir_fd=session_fd, follow_symlinks=False)
            except OSError:
                return False
            if not stat.S_ISREG(value.st_mode):
                return False
    for name in indexes:
        try:
            value = os.stat(name, dir_fd=session_fd, follow_symlinks=False)
        except OSError:
            return False
        if value.st_nlink != 1 or getattr(value, "st_flags", 0) != 0:
            return False
    return True

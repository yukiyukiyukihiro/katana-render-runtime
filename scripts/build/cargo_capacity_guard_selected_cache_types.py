from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from cargo_capacity_guard_build_script_ownership import SourcePin


@dataclass(frozen=True)
class SelectedCacheOwner:
    prefix: str
    kind: Literal["library", "binary"]
    package_id: str
    manifest: SourcePin
    source: SourcePin


@dataclass(frozen=True)
class SelectedCacheOwnership:
    root: Path
    target: Path
    profile: Path
    owners: tuple[SelectedCacheOwner, ...]
    verify: Callable[[], None]


_LIBRARY_KINDS = {"lib", "rlib", "dylib", "cdylib", "staticlib", "proc-macro"}


_BINARY_KINDS = {"bin", "test", "example", "bench"}


_KNOWN_KINDS = _LIBRARY_KINDS | _BINARY_KINDS | {"custom-build"}


_EXCLUDED_PREFIXES = {"build_script_build-"}

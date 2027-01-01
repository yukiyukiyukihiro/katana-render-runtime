from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
import os
from pathlib import Path
import re


FileRows = tuple[tuple[Path, os.stat_result], ...]


FlagGroup = tuple[FileRows, tuple[Path, ...]]


@dataclass(frozen=True)
class DifferentFlagsAnchor:
    fingerprint: Path
    crate: str
    role: str


@dataclass(frozen=True)
class DifferentFlagsOwnership:
    target: Path
    anchors: Mapping[Path, DifferentFlagsAnchor]
    cargo_selected: frozenset[Path]
    verify: Callable[[], None]
    standalone_objects: Mapping[Path, DifferentFlagsAnchor] = field(default_factory=dict)
    absent_paths: tuple[Path, ...] = ()


def different_flags_groups(
    proof: DifferentFlagsOwnership, files: Sequence[tuple[Path, os.stat_result]],
    protected: set[tuple[int, int]], references: Sequence[Path],
) -> tuple[FlagGroup, ...]:
    from cargo_capacity_guard_lock import _rust_session_parts

    proof.verify()
    aliases: defaultdict[tuple[int, int], list[tuple[Path, os.stat_result]]] = defaultdict(list)
    for path, value in files:
        aliases[value.st_dev, value.st_ino].append((path, value))
    groups: list[FlagGroup] = []
    for identity, rows in aliases.items():
        anchors = [proof.anchors[path] for path, _ in rows if path in proof.anchors]
        if (not anchors or identity in protected or len(rows) != rows[0][1].st_nlink
                or len({(anchor.fingerprint, anchor.role) for anchor in anchors}) != 1):
            continue
        anchor = anchors[0]
        sessions: set[Path] = set()
        valid = True
        for path, value in rows:
            if (getattr(value, "st_flags", 0) != 0
                    or any(path == ref or path.is_relative_to(ref) for ref in references)):
                valid = False
                break
            if path in proof.anchors:
                continue
            parts = path.relative_to(proof.target).parts
            if (len(parts) != 5 or parts[:2] != ("debug", "incremental")
                    or re.fullmatch(re.escape(anchor.crate) + r"-[0-9a-z]{13}", parts[2]) is None
                    or path not in proof.cargo_selected or _rust_session_parts(parts[3]) is None
                    or parts[3].endswith("-working")
                    or not (anchor.role == "rmeta" and path.name == "metadata.rmeta"
                            or anchor.role == "object" and path.suffix == ".o")):
                valid = False
                break
            sessions.add(path.parent)
        if valid:
            groups.append((tuple(rows), tuple(sorted(sessions))))
    proof.verify()
    return tuple(groups)

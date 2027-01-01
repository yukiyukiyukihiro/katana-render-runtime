from __future__ import annotations

import os
from pathlib import Path
from typing import TypedDict
from typing import TYPE_CHECKING


_Identity = tuple[int, int, int]
_Inode = tuple[int, int]
_Stamp = tuple[_Identity, int, int, int, int, int]
_File = tuple[Path, os.stat_result]
_Candidate = tuple[Path, Path, os.stat_result]
_Directory = tuple[Path, _Stamp, list[str]]
_Held = tuple[Path, int, _Identity]
_Fingerprint = tuple[Path, Path, list[_File], list[_Directory]]
if TYPE_CHECKING:
    _PathValue = str | os.PathLike[str]


KNOWN_PROFILE_NAMES = frozenset({"debug", "release", "krr-coverage"})


class _EvictionReportFields(TypedDict):
    candidate_paths: list[str]
    staged_paths: list[str]
    invalidated_profiles: list[str]
    retained_unknown_alias_inodes: int
    retained_protected_inodes: int
    estimated_candidate_bytes: int
    deleted_files: int
    retained_unknown_entries: int
    retained_unknown_alias_diagnostics: list[UnknownAliasDiagnostic]


class UnknownAliasDiagnostic(TypedDict):
    device: int
    inode: int
    st_nlink: int
    candidate_row_count: int
    unique_path_count: int
    paths: list[str]


class EvictionReport(_EvictionReportFields, total=False):
    retained_profiles: list[str]
    recovery_required_paths: list[str]
    recovery_required_profile: str
    retained_active_closures: int
    removed_incremental_sessions: int
    trimmed_incremental_sessions: int
    error: str

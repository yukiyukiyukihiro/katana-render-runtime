from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from collections.abc import Callable, Sequence
from cargo_capacity_guard_build_script_ownership import (
    BuildScriptOwnership, OrphanBuildScript,
)
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
)
from cargo_capacity_guard_library_alias_ownership import LibraryAliasOwnership

from cargo_capacity_guard_lock_profiles import ProfileLocks
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_lock_types import _PathValue as _PathValue

from cargo_capacity_guard_lock_types import (
    EvictionReport, _Candidate, _Directory, _File, _Fingerprint, _Held, _Identity, _Inode,
)


class Eviction:
    affected: set[Path]
    auxiliary_only_profiles: Sequence[_PathValue]
    auxiliary_profiles: Sequence[Path]
    build_script_ownership: BuildScriptOwnership | None
    candidates: list[_Candidate]
    current_bytes: int
    descriptors: dict[Path, int]
    device: int
    dry_run: bool
    epoch: ProfileLocks | None
    expected: dict[tuple[int, int], tuple[tuple[int, int, int], int, int, int, int, int]]
    fingerprints: list[_Fingerprint]
    held: list[_Held]
    identities: dict[Path, _Identity]
    inactive_prefixes: Sequence[str]
    incremental_descendants: set[Path]
    incremental_indexes: defaultdict[Path, dict[str, _Candidate]]
    incremental_members: defaultdict[Path, list[_Candidate]]
    incremental_prefixes: Sequence[str]
    incremental_sessions: dict[Path, Path]
    library_alias_files: set[Path]
    library_alias_ownership: LibraryAliasOwnership | None
    namespaces: list[tuple[Path, list[str]]]
    needed: int
    owned_files: set[Path]
    owned_members: dict[Path, list[_Candidate]]
    owned_records: tuple[OrphanBuildScript, ...]
    profile_paths: list[Path]
    protected: set[_Inode]
    protected_directory_snapshots: list[tuple[Path, list[_File], list[_Directory]]]
    protected_refs: Sequence[_PathValue]
    protected_snapshots: list[_File]
    removed_cache_leaves: set[Path]
    removed_owned_files: set[Path]
    removed_session_locks: set[Path]
    report: EvictionReport
    retained_cache_files: dict[Path, list[_File]]
    retained_profiles: Sequence[_PathValue]
    retained_session_dirs: dict[Path, _Identity]
    retained_session_files: set[Path]
    retained_session_for_file: dict[Path, Path]
    retained_session_locks: dict[Path, tuple[Path, int, _Identity]]
    retained_session_names: dict[Path, list[str]]
    retained_working_sessions: set[Path]
    root_checks: list[_Held]
    selected: list[_Candidate]
    selected_cache_collect: Callable[[], None] | None
    selected_cache_latest_rows: list[_Candidate]
    selected_cache_latest_sessions: set[Path]
    selected_cache_old_rows: list[_Candidate]
    selected_cache_ownership: SelectedCacheOwnership | None
    selected_cache_sessions: set[Path]
    selected_package_profiles: Sequence[_PathValue]
    selected_sessions: set[Path]
    staged_artifacts: list[_File]
    stages: dict[Path, Path]
    standard_selected: list[_Candidate]
    target: Path
    threshold: int
    unselected_incremental_prefixes: Sequence[str]


def initialize_eviction(job: Eviction) -> None:
    job.report = {"candidate_paths": [], "staged_paths": [], "invalidated_profiles": [],
              "retained_unknown_alias_inodes": 0, "retained_protected_inodes": 0,
              "estimated_candidate_bytes": 0, "deleted_files": 0, "retained_unknown_entries": 0,
              "retained_unknown_alias_diagnostics": []}
    job.held = []
    job.root_checks = []
    job.descriptors = {}
    job.identities = {}
    job.retained_session_locks = {}
    job.retained_session_dirs = {}
    job.retained_session_names = {}
    job.retained_session_files = set()
    job.retained_working_sessions = set()
    job.retained_session_for_file = {}
    job.retained_cache_files = {}
    job.removed_cache_leaves = set()
    job.removed_session_locks = set()
    job.owned_files = set()
    job.library_alias_files = set()
    job.owned_members = {}
    job.owned_records = ()
    job.removed_owned_files = set()
    job.selected_cache_sessions = set()
    job.selected_cache_latest_sessions = set()
    job.selected_cache_old_rows = []
    job.selected_cache_latest_rows = []
    job.selected_cache_collect = None
    job.protected_directory_snapshots = []

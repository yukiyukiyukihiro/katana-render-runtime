from __future__ import annotations

from pathlib import Path
from collections.abc import Sequence
from cargo_capacity_guard_build_script_ownership import (
    BuildScriptOwnership,
)
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
)
from cargo_capacity_guard_library_alias_ownership import LibraryAliasOwnership

from cargo_capacity_guard_lock_admission import admit_eviction as admit_eviction
from cargo_capacity_guard_lock_aliases import collect_aliases as collect_aliases
from cargo_capacity_guard_lock_context import Eviction as Eviction, initialize_eviction as initialize_eviction
from cargo_capacity_guard_lock_incremental import (
    INCREMENTAL_INDEX_NAMES as INCREMENTAL_INDEX_NAMES,
    _RUST_SESSION_LOCK_PREFIX as _RUST_SESSION_LOCK_PREFIX,
    _RUST_SESSION_NAME as _RUST_SESSION_NAME, _WORKING_SESSION_FILE as _WORKING_SESSION_FILE,
    _acquire_incremental_session_lock as _acquire_incremental_session_lock,
    _incremental_index_closure as _incremental_index_closure,
    _known_session_members as _known_session_members,
    _rust_session_lock_name as _rust_session_lock_name,
    _rust_session_parts as _rust_session_parts,
)
from cargo_capacity_guard_lock_paths import (
    _fingerprint_files as _fingerprint_files, _identity as _identity,
    _metadata_at as _metadata_at, _profiles as _profiles, _regular as _regular,
    _stamp as _stamp, retained_profile_paths as retained_profile_paths,
)
from cargo_capacity_guard_lock_process import (
    busy_processes as busy_processes, is_successful_build as is_successful_build,
)
from cargo_capacity_guard_lock_profiles import ProfileLocks as ProfileLocks
from cargo_capacity_guard_lock_retained import inspect_retained_sessions as inspect_retained_sessions
from cargo_capacity_guard_lock_runtime import (
    GuardLock as GuardLock, _PosixLockApi as _PosixLockApi,
    _WindowsLockApi as _WindowsLockApi, _windows_lock_api as _windows_lock_api,
    fcntl as fcntl,
)
from cargo_capacity_guard_lock_runtime_release import release_eviction as release_eviction
from cargo_capacity_guard_lock_scan import scan_profiles as scan_profiles
from cargo_capacity_guard_lock_selection import (
    check_selection as check_selection, select_artifacts as select_artifacts,
)
from cargo_capacity_guard_lock_transaction import (
    purge_artifacts as purge_artifacts, stage_artifacts as stage_artifacts,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cargo_capacity_guard_lock_types import _PathValue as _PathValue

from cargo_capacity_guard_lock_types import (
    EvictionReport as EvictionReport, KNOWN_PROFILE_NAMES as KNOWN_PROFILE_NAMES,
    UnknownAliasDiagnostic as UnknownAliasDiagnostic, _Candidate as _Candidate,
    _Directory as _Directory, _File as _File, _Fingerprint as _Fingerprint, _Held as _Held,
    _Identity as _Identity, _Inode as _Inode, _Stamp as _Stamp,
)
from cargo_capacity_guard_lock_verification import (
    verify_roots as verify_roots, verify_session_lock as verify_session_lock,
    verify_session_locks as verify_session_locks,
)


def evict_artifacts(
    target: Path, threshold: int, current_bytes: int, dry_run: bool,
    protected_refs: Sequence[_PathValue] = (), epoch: ProfileLocks | None = None,
    incremental_prefixes: Sequence[str] = (), inactive_prefixes: Sequence[str] = (),
    retained_profiles: Sequence[_PathValue] = (),
    auxiliary_only_profiles: Sequence[_PathValue] = (),
    unselected_incremental_prefixes: Sequence[str] = (),
    selected_package_profiles: Sequence[_PathValue] = (),
    build_script_ownership: BuildScriptOwnership | None = None,
    selected_cache_ownership: SelectedCacheOwnership | None = None,
    library_alias_ownership: LibraryAliasOwnership | None = None,
) -> tuple[int, EvictionReport]:
    """Invalidate fingerprints before one finite eviction of managed cache files."""
    job = Eviction()
    job.target = target
    job.threshold = threshold
    job.current_bytes = current_bytes
    job.dry_run = dry_run
    job.protected_refs = protected_refs
    job.epoch = epoch
    job.incremental_prefixes = incremental_prefixes
    job.inactive_prefixes = inactive_prefixes
    job.retained_profiles = retained_profiles
    job.auxiliary_only_profiles = auxiliary_only_profiles
    job.unselected_incremental_prefixes = unselected_incremental_prefixes
    job.selected_package_profiles = selected_package_profiles
    job.build_script_ownership = build_script_ownership
    job.selected_cache_ownership = selected_cache_ownership
    job.library_alias_ownership = library_alias_ownership
    initialize_eviction(job)
    try:
        admit_eviction(job)
        scan_profiles(job)
        collect_aliases(job)
        select_artifacts(job)
        result = check_selection(job)
        if result is not None:
            return result
        stage_artifacts(job)
        return purge_artifacts(job)
    except (OSError, RuntimeError) as error:
        job.report["error"] = str(error)
        if job.report["invalidated_profiles"]:
            job.report["recovery_required_paths"] = [str(path.relative_to(job.target)) for path in job.stages.values()]
        return 1, job.report
    finally:
        release_eviction(job)

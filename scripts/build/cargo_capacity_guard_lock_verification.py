from __future__ import annotations
import cargo_capacity_guard_lock_paths

import os
from pathlib import Path
from collections.abc import Iterable
from cargo_capacity_guard_build_script_ownership import (
    verify_orphan_build_scripts,
)

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_paths import _fingerprint_files, _identity, _stamp


def verify_session_lock(job: Eviction, session: Path) -> None:
    lock_path, lock_fd, lock_identity = job.retained_session_locks[session]
    parent_fd = job.descriptors[lock_path.parent]
    lock_value = os.stat(lock_path.name, dir_fd=parent_fd, follow_symlinks=False)
    if (_identity(os.fstat(lock_fd)) != lock_identity
            or _identity(lock_value) != lock_identity or lock_value.st_nlink != 1):
        raise RuntimeError("incremental session lock changed")
    if session in job.retained_cache_files and getattr(lock_value, "st_flags", 0) != 0:
        raise RuntimeError("incremental cache lock flags changed")
def verify_session_locks(job: Eviction) -> None:
    for session in job.retained_session_locks:
        if session not in job.removed_session_locks:
            verify_session_lock(job, session)
def verify_roots(job: Eviction, parents: Iterable[Path] = (), full: bool = False) -> None:
    if job.epoch is not None:
        if (job.library_alias_ownership is not None
                and job.epoch.input_check is job.library_alias_ownership.verify):
            # alias証跡のfull input/tool snapshotは下段で実行するため、変異検出用のidentity順序を維持する。
            job.epoch._verify_identities()
        elif full:
            job.epoch.verify()
        else:
            job.epoch._verify_identities()
    checks = list(job.held if full else job.root_checks)
    for parent in parents:
        chain = []
        while parent in job.descriptors:
            chain.append((parent, job.descriptors[parent], job.identities[parent]))
            parent = parent.parent
        checks.extend(reversed(chain))
    seen = set()
    for path, descriptor, identity in checks:
        if descriptor in seen:
            continue
        seen.add(descriptor)
        parent_fd = job.descriptors.get(path.parent)
        named = (os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
                 if parent_fd is not None else path.lstat())
        if (_identity(os.fstat(descriptor)) != identity
                or _identity(named) != identity):
            raise RuntimeError("cache root identity changed")
    verify_session_locks(job)
    if job.library_alias_ownership is not None:
        job.library_alias_ownership.verify()
        if job.epoch is not None and job.epoch.input_check is job.library_alias_ownership.verify:
            job.epoch._verify_identities()
    for path, files, directories in job.protected_directory_snapshots:
        current_files, current_directories = _fingerprint_files(path, job.device)
        if ([(p, _stamp(v)) for p, v in files] != [(p, _stamp(v)) for p, v in current_files]
                or directories != current_directories):
            raise RuntimeError("protected directory closure changed")
    if job.build_script_ownership is not None:
        verify_orphan_build_scripts(job.build_script_ownership, job.descriptors[job.build_script_ownership.profile],
                                    job.descriptors, job.owned_records, job.removed_owned_files)
    for session, files in job.retained_cache_files.items():
        expected_names = sorted(name for name in job.retained_session_names[session]
                                if session / name not in job.removed_cache_leaves)
        if sorted(os.listdir(job.descriptors[session])) != expected_names:
            raise RuntimeError("incremental cache namespace changed")
        if getattr(os.fstat(job.descriptors[session]), "st_flags", 0) != 0:
            raise RuntimeError("incremental cache directory flags changed")
        for path, value in files:
            actual = cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[session], path.name, job.device)
            if (_stamp(actual) != _stamp(value)
                    or getattr(actual, "st_flags", 0) != getattr(value, "st_flags", 0)):
                raise RuntimeError("retained incremental output changed")

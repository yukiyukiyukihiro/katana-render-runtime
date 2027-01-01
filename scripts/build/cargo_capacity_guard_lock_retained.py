from __future__ import annotations
import cargo_capacity_guard_lock_incremental
import cargo_capacity_guard_lock_paths

import os
import re
import stat
import time
from collections import Counter
from pathlib import Path
from cargo_capacity_guard_selected_cache_ownership import (
    binary_cache_members,
)

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_incremental import (
    INCREMENTAL_INDEX_NAMES, _known_session_members,
    _rust_session_lock_name, _rust_session_parts,
)
from cargo_capacity_guard_lock_paths import _identity


def inspect_retained_sessions(
    job: Eviction, path: Path, descriptor: int, names: list[str],
    owner: Path, incremental_root: Path, selected_cache_visit: bool,
) -> None:
    if job.retained_profiles and owner in job.retained_profiles and path.parent == incremental_root:
        unselected_owner = (
            owner in job.selected_package_profiles
            and any(re.fullmatch(re.escape(prefix) + r"[0-9a-z]{13}", path.name)
                    for prefix in job.unselected_incremental_prefixes)
        )
        cache_owner = next((item for item in job.selected_cache_ownership.owners
                            if re.fullmatch(re.escape(item.prefix) + r"[0-9a-z]{13}", path.name)), None) if (
            selected_cache_visit and job.selected_cache_ownership is not None
        ) else None
        lock_prefix_counts = Counter(
            lock_name for name in names
            if (lock_name := _rust_session_lock_name(name)) is not None
        )
        parsed_sessions: list[tuple[str, int, str]] = []
        for child_name in names:
            parsed = _rust_session_parts(child_name)
            if parsed is None:
                continue
            try:
                child_value = os.stat(child_name, dir_fd=descriptor, follow_symlinks=False)
            except OSError:
                continue
            if stat.S_ISDIR(child_value.st_mode) and child_value.st_dev == job.device:
                parsed_sessions.append((child_name, parsed[0], parsed[1]))
        latest_finalized = max(
            (timestamp for _, timestamp, suffix in parsed_sessions if suffix != "working"),
            default=-1,
        )
        now_micros = time.time_ns() // 1000
        for child_name, timestamp, suffix in parsed_sessions:
            session_path = path / child_name
            finalized = suffix != "working"
            lock_name = _rust_session_lock_name(child_name)
            if lock_name is None or lock_prefix_counts[lock_name] != 1:
                continue
            eligible = (timestamp < latest_finalized if finalized
                        else now_micros - timestamp > 10_000_000)
            if unselected_owner:
                eligible = finalized
            if cache_owner is not None:
                eligible = finalized
            if job.selected_cache_ownership is not None and owner == job.selected_cache_ownership.profile and not finalized:
                eligible = False
            if not eligible:
                continue
            if (job.library_alias_ownership is not None and selected_cache_visit
                    and session_path in job.retained_session_locks
                    and session_path not in job.selected_cache_sessions):
                continue
            lock = cargo_capacity_guard_lock_incremental._acquire_incremental_session_lock(
                path, descriptor, child_name, job.device, job.protected,
            )
            if lock is None:
                continue
            lock_fd, lock_path, lock_identity = lock
            session_fd: int | None = None
            try:
                session_fd = os.open(child_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                     dir_fd=descriptor)
                session_value = os.fstat(session_fd)
                named_value = os.stat(child_name, dir_fd=descriptor, follow_symlinks=False)
                session_names = sorted(os.listdir(session_fd))
                cache_leaves_only = unselected_owner and finalized and "metadata.rmeta" in session_names
                selected_cache = cache_owner is not None and finalized
                # 同じCargo lib targetのtest-mode cacheにはrmetaがなく、既存binary形でindicesだけを再生成できる。
                selected_schema = (
                    _known_session_members(session_fd, session_names, True, True)
                    if cache_owner is not None and cache_owner.kind == "library"
                    and "metadata.rmeta" in session_names
                    else binary_cache_members(session_fd, session_names)
                ) if selected_cache else False
                if selected_cache:
                    cache_leaves_only = selected_schema
                strict_optional_cache = (
                    job.selected_cache_ownership is not None and owner == job.selected_cache_ownership.profile
                )
                if (_identity(session_value) != _identity(named_value)
                        or session_value.st_dev != job.device
                        or strict_optional_cache and not cache_leaves_only
                        or (not selected_schema if selected_cache else
                            not _known_session_members(session_fd, session_names, finalized, cache_leaves_only))
                        or cache_leaves_only and (
                            getattr(session_value, "st_flags", 0) != 0
                            or getattr(os.fstat(lock_fd), "st_flags", 0) != 0
                            or not os.access(session_path, os.W_OK | os.X_OK, effective_ids=True)
                        )):
                    os.close(session_fd)
                    session_fd = None
                    os.close(lock_fd)
                    continue
                candidate_names = (
                    sorted({"dep-graph.bin", "query-cache.bin"}.intersection(session_names))
                    if selected_cache or strict_optional_cache else sorted(INCREMENTAL_INDEX_NAMES.intersection(session_names))
                    if cache_leaves_only else session_names
                )
                preserved_cache_files = [
                    (session_path / name, cargo_capacity_guard_lock_paths._metadata_at(session_fd, name, job.device))
                    for name in session_names if cache_leaves_only and name not in candidate_names
                ]
                job.retained_session_locks[session_path] = (lock_path, lock_fd, lock_identity)
                job.retained_session_dirs[session_path] = _identity(session_value)
                job.retained_session_names[session_path] = session_names
                if cache_leaves_only:
                    job.retained_cache_files[session_path] = preserved_cache_files
                if selected_cache:
                    job.selected_cache_sessions.add(session_path)
                    if timestamp == latest_finalized:
                        job.selected_cache_latest_sessions.add(session_path)
                job.retained_session_files.update(session_path / filename for filename in candidate_names)
                if not finalized:
                    job.retained_working_sessions.add(session_path)
                job.retained_session_for_file.update(
                    (session_path / filename, session_path) for filename in candidate_names
                )
                os.close(session_fd)
                session_fd = None
            except (OSError, RuntimeError):
                if session_fd is not None:
                    os.close(session_fd)
                os.close(lock_fd)

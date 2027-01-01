from __future__ import annotations
import cargo_capacity_guard_lock_incremental
import cargo_capacity_guard_lock_paths

import os
from pathlib import Path
from cargo_capacity_guard_library_alias_ownership import library_alias_groups

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_incremental import (
    INCREMENTAL_INDEX_NAMES, _known_session_members,
)
from cargo_capacity_guard_lock_paths import _fingerprint_files, _identity, _stamp
from cargo_capacity_guard_lock_types import _Candidate


def collect_aliases(job: Eviction) -> None:
    if job.library_alias_ownership is not None:
        references = [Path(value) for value in job.protected_refs]
        census, _ = _fingerprint_files(job.target, job.device)
        # クォータ目標の達成可否は結果判定の責務にし、所有証明を抑制しない。
        groups = library_alias_groups(job.library_alias_ownership, census, job.protected, references)

        def hold_alias_parent(path: Path) -> int:
            existing = next((fd for item, fd, _ in job.held if item == path), None)
            if existing is not None:
                return existing
            parent = hold_alias_parent(path.parent)
            descriptor = os.open(path.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            value = os.fstat(descriptor)
            job.held.append((path, descriptor, _identity(value)))
            if (value.st_dev != job.device or getattr(value, "st_flags", 0) != 0
                    or _identity(value) != _identity(os.stat(path.name, dir_fd=parent, follow_symlinks=False))):
                raise RuntimeError("library alias parent changed")
            job.namespaces.append((path, sorted(os.listdir(descriptor))))
            return descriptor

        for group in groups:
            indexes_for_group: list[_Candidate] = []
            eligible = True
            for session in group.sessions:
                owner_fd = hold_alias_parent(session.parent)
                session_fd = hold_alias_parent(session)
                names = sorted(os.listdir(session_fd))
                if (not _known_session_members(session_fd, names, True, True)
                        or any((cargo_capacity_guard_lock_paths._metadata_at(session_fd, name, job.device).st_dev,
                                cargo_capacity_guard_lock_paths._metadata_at(session_fd, name, job.device).st_ino) in job.protected
                               for name in names)
                        or any(ref.is_relative_to(session) or session.is_relative_to(ref)
                               for ref in references)):
                    eligible = False
                    break
                if session not in job.retained_session_locks:
                    acquired = cargo_capacity_guard_lock_incremental._acquire_incremental_session_lock(
                        session.parent, owner_fd, session.name, job.device, job.protected,
                    )
                    if acquired is None:
                        eligible = False
                        break
                    lock_fd, lock_path, lock_identity = acquired
                    job.retained_session_locks[session] = (lock_path, lock_fd, lock_identity)
                    job.retained_session_dirs[session] = _identity(os.fstat(session_fd))
                    job.retained_session_names[session] = names
                    job.retained_cache_files[session] = [
                        (session / name, cargo_capacity_guard_lock_paths._metadata_at(session_fd, name, job.device)) for name in names
                    ]
                for name in ("dep-graph.bin", "query-cache.bin"):
                    if name in names:
                        indexes_for_group.append((job.target / "debug", session / name,
                                                  cargo_capacity_guard_lock_paths._metadata_at(session_fd, name, job.device)))
            if not eligible:
                continue
            rows = [(job.target / "debug", path, value) for path, value in group.files]
            bound = list({row[1]: row for row in rows + indexes_for_group}.values())
            for row in bound:
                profile, path, value = row
                parent_fd = hold_alias_parent(path.parent)
                if _stamp(cargo_capacity_guard_lock_paths._metadata_at(parent_fd, path.name, job.device)) != _stamp(value):
                    raise RuntimeError("library alias changed during admission")
                job.owned_files.add(path)
                job.library_alias_files.add(path)
                job.owned_members[path] = bound
                if path.parent in group.sessions:
                    session = path.parent
                    job.retained_session_files.add(path)
                    job.retained_session_for_file[path] = session
                    job.incremental_sessions[path] = session
                    if not any(item[1] == path for item in job.incremental_members[session]):
                        job.incremental_members[session].append(row)
                    if path.name in INCREMENTAL_INDEX_NAMES:
                        job.incremental_indexes[session][path.name] = row
                    job.retained_cache_files[session] = [
                        item for item in job.retained_cache_files[session] if item[0] != path
                    ]
                if not any(item[1] == path for item in job.candidates):
                    job.candidates.append(row)
        job.library_alias_ownership.verify()
        debug_objects = job.library_alias_ownership.debug_objects
        if debug_objects is not None and debug_objects.snapshot is not None:
            # consumer証明付きの選択は、そのsnapshotが検証したobject/index集合に閉じる。
            admitted_paths = {path for path, _ in (*debug_objects.snapshot.objects,
                                                    *debug_objects.snapshot.indexes,
                                                    *debug_objects.snapshot.archives)}
            job.candidates[:] = [row for row in job.candidates if row[1] in admitted_paths]
            job.selected_cache_old_rows[:] = [row for row in job.selected_cache_old_rows
                                          if row[1] in admitted_paths]
            job.selected_cache_latest_rows[:] = [row for row in job.selected_cache_latest_rows
                                             if row[1] in admitted_paths]
            job.selected_cache_collect = None
        if job.library_alias_ownership.archives_only:
            # ARCHIVES-onlyはLLVMに束縛したarchive群だけを選び、一般cacheを混在させない。
            job.candidates[:] = [row for row in job.candidates if row[1] in job.library_alias_files]
            job.selected_cache_old_rows.clear()
            job.selected_cache_latest_rows.clear()
            job.selected_cache_collect = None

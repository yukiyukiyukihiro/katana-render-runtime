from __future__ import annotations
import cargo_capacity_guard_lock_paths

import os
import re
import stat
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard_build_script_ownership import (
    orphan_build_scripts,
)
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
)

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_incremental import (
    INCREMENTAL_INDEX_NAMES, _WORKING_SESSION_FILE, _incremental_session,
)
from cargo_capacity_guard_lock_paths import _fingerprint_files, _identity, _stamp
from cargo_capacity_guard_lock_retained import inspect_retained_sessions


def scan_profiles(job: Eviction) -> None:
    for profile in job.profile_paths:
        descriptor = os.open(profile, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        job.held.append((profile, descriptor, _identity(os.fstat(descriptor))))
        if os.fstat(descriptor).st_dev != job.device:
            raise RuntimeError("profile device boundary")
        fp = profile / ".fingerprint"
        recovery = sorted(profile.glob(".capacity-invalidated-*"))
        if recovery or not fp.exists():
            job.report["recovery_required_paths"] = [str(path.relative_to(job.target)) for path in recovery]
            job.report["recovery_required_profile"] = str(profile.relative_to(job.target))
            raise RuntimeError("interrupted fingerprint invalidation requires bounded recovery; artifacts retained")
        fp_files, fp_dirs = _fingerprint_files(fp, job.device)
        job.fingerprints.append((profile, fp, fp_files, fp_dirs))
        if not job.auxiliary_profiles:
            for name in ("deps", "examples"):
                directory = profile / name
                if not directory.exists():
                    continue
                descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                job.held.append((directory, descriptor, _identity(os.fstat(descriptor))))
                if os.fstat(descriptor).st_dev != job.device:
                    raise RuntimeError("artifact device boundary")
                names = sorted(os.listdir(descriptor))
                job.namespaces.append((directory, names))
                for filename in names:
                    # Cargoの管理namespaceにある既知形式だけを扱い、名前からfingerprint hashを結合しない。
                    if not re.search(r"-[0-9a-f]{16}(?:\.|$)", filename):
                        job.report["retained_unknown_entries"] += 1
                        continue
                    suffix = Path(filename).suffix
                    if suffix not in {"", ".rlib", ".rmeta", ".so", ".dylib", ".dll", ".lib", ".a",
                                      ".exe", ".d", ".o", ".obj", ".dwo", ".dwp", ".pdb"}:
                        job.report["retained_unknown_entries"] += 1
                        continue
                    path = directory / filename
                    if not stat.S_ISREG(os.stat(filename, dir_fd=descriptor, follow_symlinks=False).st_mode):
                        job.report["retained_unknown_entries"] += 1
                        continue
                    job.candidates.append((profile, path, cargo_capacity_guard_lock_paths._metadata_at(descriptor, filename, job.device)))
        profile_prefixes = tuple(job.incremental_prefixes)
        if job.retained_profiles and profile not in job.retained_profiles:
            profile_prefixes += tuple(job.inactive_prefixes)
        if profile in job.selected_package_profiles:
            profile_prefixes += tuple(job.unselected_incremental_prefixes)
        if job.library_alias_ownership is not None:
            profile_prefixes = ()
        if profile_prefixes or job.selected_cache_ownership is not None and profile == job.selected_cache_ownership.profile:
            incremental = profile / "incremental"
            if incremental.exists():
                root_fd = os.open(incremental, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                root_value = os.fstat(root_fd)
                job.held.append((incremental, root_fd, _identity(root_value)))
                if root_value.st_dev != job.device:
                    raise RuntimeError("incremental device boundary")
                root_names = sorted(os.listdir(root_fd))
                job.namespaces.append((incremental, root_names))
                def visit_incremental(
                    path: Path, parent_fd: int, owner: Path = profile,
                    incremental_root: Path = incremental,
                    selected_cache_visit: bool = False,
                ) -> None:
                    if (job.library_alias_ownership is not None and selected_cache_visit
                            and path in job.retained_session_locks and path not in job.selected_cache_sessions):
                        return
                    descriptor = os.open(path.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                         dir_fd=parent_fd)
                    value = os.fstat(descriptor)
                    job.held.append((path, descriptor, _identity(value)))
                    job.incremental_descendants.add(path)
                    named = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
                    if value.st_dev != job.device or _identity(value) != _identity(named):
                        raise RuntimeError("incremental directory identity changed")
                    names = sorted(os.listdir(descriptor))
                    job.namespaces.append((path, names))
                    inspect_retained_sessions(job, path, descriptor, names, owner, incremental_root, selected_cache_visit)
                    for filename in names:
                        child = path / filename
                        item = os.stat(filename, dir_fd=descriptor, follow_symlinks=False)
                        if item.st_dev != job.device:
                            raise RuntimeError("incremental device boundary")
                        if stat.S_ISDIR(item.st_mode):
                            visit_incremental(child, descriptor, owner, incremental_root, selected_cache_visit)
                        elif stat.S_ISREG(item.st_mode):
                            session = _incremental_session(child, owner)
                            working_session = (child.parent if child.parent in job.retained_working_sessions
                                               and filename == _WORKING_SESSION_FILE else None)
                            retained_profile = owner in job.retained_profiles
                            retained_eligible = (child in job.retained_session_files if retained_profile else True)
                            if (session is not None and retained_eligible
                                    and (filename in INCREMENTAL_INDEX_NAMES or child.suffix == ".o")):
                                row = (owner, child, cargo_capacity_guard_lock_paths._metadata_at(descriptor, filename, job.device))
                                if session in job.selected_cache_sessions:
                                    destination = (job.selected_cache_latest_rows if session in job.selected_cache_latest_sessions
                                                   else job.selected_cache_old_rows)
                                    destination.append(row)
                                else:
                                    job.candidates.append(row)
                                job.incremental_sessions[child] = session
                                job.incremental_members[session].append(row)
                                if filename in INCREMENTAL_INDEX_NAMES:
                                    job.incremental_indexes[session][filename] = row
                            elif working_session is not None:
                                job.candidates.append((owner, child, cargo_capacity_guard_lock_paths._metadata_at(descriptor, filename, job.device)))
                            elif session in job.retained_cache_files:
                                pass
                            elif retained_profile and session is not None:
                                job.report["retained_unknown_entries"] += 1
                            else:
                                job.report["retained_unknown_entries"] += 1
                        else:
                            raise RuntimeError("unknown incremental kind; artifacts retained")
                    if (_stamp(value) != _stamp(os.fstat(descriptor))
                            or names != sorted(os.listdir(descriptor))):
                        raise RuntimeError("incremental changed during selection")
                for filename in root_names:
                    known_unselected = any(
                        re.fullmatch(re.escape(prefix) + r"[0-9a-z]{13}", filename)
                        for prefix in job.unselected_incremental_prefixes
                    ) if profile in job.selected_package_profiles else False
                    existing_prefixes = tuple(job.incremental_prefixes) + (
                        tuple(job.inactive_prefixes) if job.retained_profiles and profile not in job.retained_profiles else ()
                    )
                    known_existing = any(
                        re.fullmatch(re.escape(prefix) + r"[0-9a-z]{13}", filename)
                        if profile in job.selected_package_profiles else filename.startswith(prefix)
                        for prefix in existing_prefixes
                    )
                    if known_unselected or known_existing:
                        visit_incremental(incremental / filename, root_fd)
                    else:
                        job.report["retained_unknown_entries"] += 1
                if job.selected_cache_ownership is not None and profile == job.selected_cache_ownership.profile:
                    def collect_selected_cache(
                        cache_names: list[str] = root_names, cache_path: Path = incremental,
                        cache_fd: int = root_fd, cache_profile: Path = profile,
                        visit: Callable[[Path, int, Path, Path, bool], None] = visit_incremental,
                        cache_proof: SelectedCacheOwnership = job.selected_cache_ownership,
                    ) -> None:
                        cache_proof.verify()
                        for filename in cache_names:
                            if any(re.fullmatch(re.escape(item.prefix) + r"[0-9a-z]{13}", filename)
                                   for item in cache_proof.owners):
                                visit(cache_path / filename, cache_fd, cache_profile, cache_path, True)
                        if cache_names != sorted(os.listdir(cache_fd)):
                            raise RuntimeError("selected cache namespace changed during admission")

                    job.selected_cache_collect = collect_selected_cache
                if root_names != sorted(os.listdir(root_fd)):
                    raise RuntimeError("incremental namespace changed during selection")
        if job.build_script_ownership is not None and profile == job.build_script_ownership.profile:
            build = profile / "build"
            profile_fd = next(fd for path, fd, _ in job.held if path == profile)
            build_fd = os.open("build", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=profile_fd)
            job.held.append((build, build_fd, _identity(os.fstat(build_fd))))
            job.namespaces.append((build, sorted(os.listdir(build_fd))))
            job.owned_records = orphan_build_scripts(job.build_script_ownership, profile_fd, build_fd, job.device, job.protected)
            for record in job.owned_records:
                owner_fd = os.open(record.directory.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                   dir_fd=build_fd)
                if _identity(os.fstat(owner_fd)) != record.identity:
                    os.close(owner_fd)
                    raise RuntimeError("compiled build-script owner changed after selection")
                job.held.append((record.directory, owner_fd, record.identity))
                rows = [(profile, path, value) for path, value in record.leaves]
                job.candidates.extend(rows)
                for _, path, _ in rows:
                    job.owned_files.add(path)
                    job.owned_members[path] = rows

from __future__ import annotations
import cargo_capacity_guard_lock_paths

import os
import uuid
from collections import defaultdict
from pathlib import Path
from collections.abc import Sequence
from cargo_capacity_guard_build_script_ownership import (
    file_stamp,
)

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_paths import _identity, _stamp
from cargo_capacity_guard_lock_types import EvictionReport, _File, _Identity, _Inode, _Stamp
from cargo_capacity_guard_lock_verification import verify_roots, verify_session_lock


def stage_artifacts(job: Eviction) -> None:
    def hold_directory(path: Path, parent_fd: int, name: str, identity: _Identity, root: bool = False) -> int:
        descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        job.held.append((path, descriptor, identity))
        if _identity(os.fstat(descriptor)) != identity:
            raise RuntimeError("stage directory identity changed")
        job.descriptors[path] = descriptor
        job.identities[path] = identity
        if root:
            job.root_checks.append((path, descriptor, identity))
        return descriptor
    def destination_absent(descriptor: int, name: str) -> None:
        try:
            os.stat(name, dir_fd=descriptor, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise RuntimeError("unknown stage destination exists")
    # 全元fingerprint pathを先に外す。途中失敗しても旧hashを戻さず、次buildに再生成を要求する。
    job.stages = {}
    for profile, fp, _files, directories in job.fingerprints:
        if profile not in job.affected:
            continue
        verify_roots(job)
        stage = profile / (".capacity-invalidated-" + uuid.uuid4().hex)
        destination_absent(job.descriptors[profile], stage.name)
        if _identity(os.stat(fp.name, dir_fd=job.descriptors[profile], follow_symlinks=False)) != directories[0][1][0]:
            raise RuntimeError("fingerprint root changed before invalidation")
        os.rename(fp.name, stage.name, src_dir_fd=job.descriptors[profile], dst_dir_fd=job.descriptors[profile])
        job.stages[profile] = stage
        job.report["invalidated_profiles"].append(str(profile.relative_to(job.target)))
        if fp.exists():
            raise RuntimeError("fingerprint invalidation incomplete")
        for path, stamp, _ in directories:
            staged_directory = stage / path.relative_to(fp)
            parent = profile if path == fp else staged_directory.parent
            hold_directory(staged_directory, job.descriptors[parent], staged_directory.name, stamp[0], root=path == fp)
    verify_roots(job, full=True)
    job.staged_artifacts = []
    job.expected = {(value.st_dev, value.st_ino): _stamp(value) for _, _, value in job.standard_selected}
    for profile, path, value in job.standard_selected:
        verify_roots(job, (path.parent,))
        key = value.st_dev, value.st_ino
        if _stamp(cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[path.parent], path.name, job.device)) != job.expected[key]:
            raise RuntimeError("artifact changed during staging")
        staged = job.stages[profile] / (".capacity-artifact-" + uuid.uuid4().hex)
        destination_absent(job.descriptors[staged.parent], staged.name)
        os.rename(path.name, staged.name, src_dir_fd=job.descriptors[path.parent], dst_dir_fd=job.descriptors[staged.parent])
        job.report["staged_paths"].append(str(path.relative_to(job.target)))
        staged_value = cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[staged.parent], staged.name, job.device)
        stamp = _stamp(staged_value)
        if stamp[:4] + stamp[5:] != job.expected[key][:4] + job.expected[key][5:]:
            raise RuntimeError("staged artifact identity changed")
        job.expected[key] = stamp
        job.staged_artifacts.append((staged, value))


def purge_artifacts(job: Eviction) -> tuple[int, EvictionReport]:
    def purge(rows: Sequence[_File], stamps: dict[_Inode, _Stamp], artifacts: bool) -> None:
        aliases: defaultdict[_Inode, list[Path]] = defaultdict(list)
        for path, value in rows:
            aliases[(value.st_dev, value.st_ino)].append(path)
        for key, paths in aliases.items():
            if stamps[key][1] != len(paths):
                raise RuntimeError("staged alias closure changed")
            for index, path in enumerate(paths):
                verify_roots(job, (path.parent,))
                if _stamp(cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[path.parent], path.name, job.device)) != stamps[key]:
                    raise RuntimeError("staged leaf changed before purge")
                session = job.retained_session_for_file.get(path)
                if session is not None:
                    verify_session_lock(job, session)
                os.unlink(path.name, dir_fd=job.descriptors[path.parent])
                if path in job.owned_files:
                    job.removed_owned_files.add(path)
                if session in job.retained_cache_files:
                    job.removed_cache_leaves.add(path)
                if artifacts:
                    job.report["deleted_files"] += 1
                transition = None
                if index + 1 < len(paths):
                    next_path = paths[index + 1]
                    next_value = cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[next_path.parent], next_path.name, job.device)
                    actual = _stamp(next_value)
                    previous = stamps[key]
                    # 自分のunlinkによるnlink減少とctime更新だけを次aliasへ引き継ぐ。
                    if (actual[0] != previous[0] or actual[1] != previous[1] - 1
                            or actual[2:4] != previous[2:4] or actual[5] != previous[5]):
                        raise RuntimeError("alias changed after owned unlink")
                    stamps[key] = actual
                    transition = file_stamp(next_value)
                if (job.library_alias_ownership is not None and job.library_alias_ownership.debug_objects is not None
                        and path in job.owned_files):
                    job.library_alias_ownership.debug_objects.record_owned_unlink(path, transition)
    # 全staged artifactのrename完了後、purge開始前にもsource変化を拒否する。
    verify_roots(job, full=True)
    purge(job.staged_artifacts, job.expected, True)
    verify_roots(job, full=True)
    fp_rows = [(job.stages[profile] / path.relative_to(profile / ".fingerprint"), value)
               for profile, _, files, _ in job.fingerprints if profile in job.affected
               for path, value in files]
    purge(fp_rows, {(value.st_dev, value.st_ino): _stamp(value) for _, value in fp_rows}, False)
    for profile, _, _files, directories in job.fingerprints:
        if profile not in job.affected:
            continue
        stage = job.stages[profile]
        for path, _, _ in reversed(directories):
            staged = stage / path.relative_to(profile / ".fingerprint")
            verify_roots(job, (staged,))
            os.rmdir(staged.name, dir_fd=job.descriptors[staged.parent])
            descriptor = job.descriptors.pop(staged)
            job.identities.pop(staged)
            job.held[:] = [row for row in job.held if row[1] != descriptor]
            job.root_checks[:] = [row for row in job.root_checks if row[1] != descriptor]
            os.close(descriptor)
        os.mkdir(".fingerprint", dir_fd=job.descriptors[profile])
    retained_rows = [(path, value) for _, path, value in job.selected if path in job.retained_session_files | job.owned_files]
    if retained_rows:
        retained_stamps = {(value.st_dev, value.st_ino): _stamp(value) for _, value in retained_rows}
        purge(retained_rows, retained_stamps, True)
        rows_by_path = {path: value for path, value in retained_rows}
        for session in sorted(job.selected_sessions):
            session_fd = job.descriptors[session]
            owner_fd = job.descriptors[session.parent]
            session_identity = job.retained_session_dirs[session]
            named_session = os.stat(session.name, dir_fd=owner_fd, follow_symlinks=False)
            if session in job.retained_cache_files:
                expected_remaining = sorted(name for name in job.retained_session_names[session]
                                            if session / name not in rows_by_path)
                if sorted(os.listdir(session_fd)) != expected_remaining:
                    raise RuntimeError("incremental cache namespace changed after trimming")
                verify_roots(job, (session,))
                job.report["trimmed_incremental_sessions"] = job.report.get("trimmed_incremental_sessions", 0) + 1
                continue
            if (_identity(os.fstat(session_fd)) != session_identity
                    or _identity(named_session) != session_identity
                    or os.listdir(session_fd)):
                raise RuntimeError("incremental session changed before removal")
            verify_session_lock(job, session)
            expected_names = job.retained_session_names[session]
            if any(session / name not in rows_by_path for name in expected_names):
                raise RuntimeError("incremental session closure incomplete")
            os.rmdir(session.name, dir_fd=owner_fd)
            job.descriptors.pop(session, None)
            job.identities.pop(session, None)
            job.held[:] = [row for row in job.held if row[1] != session_fd]
            job.root_checks[:] = [row for row in job.root_checks if row[1] != session_fd]
            os.close(session_fd)
            lock_path, _lock_fd, lock_identity = job.retained_session_locks[session]
            if _identity(os.fstat(_lock_fd)) != lock_identity:
                raise RuntimeError("incremental session lock descriptor changed")
            lock_value = os.stat(lock_path.name, dir_fd=owner_fd, follow_symlinks=False)
            if _identity(lock_value) != lock_identity or lock_value.st_nlink != 1:
                raise RuntimeError("incremental session lock changed before removal")
            os.unlink(lock_path.name, dir_fd=owner_fd)
            job.removed_session_locks.add(session)
            job.report["removed_incremental_sessions"] = job.report.get("removed_incremental_sessions", 0) + 1
    verify_roots(job, full=True)
    return 0, job.report

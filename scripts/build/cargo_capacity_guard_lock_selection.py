from __future__ import annotations
import cargo_capacity_guard_lock_paths

import os
from collections import Counter, defaultdict
from collections.abc import Sequence

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_incremental import INCREMENTAL_INDEX_NAMES, _incremental_index_closure
from cargo_capacity_guard_lock_paths import _fingerprint_files, _reference_metadata, _stamp
from cargo_capacity_guard_lock_types import EvictionReport, _Candidate, _Inode
from cargo_capacity_guard_lock_verification import verify_roots


def select_artifacts(job: Eviction) -> None:
    aliases: defaultdict[_Inode, list[_Candidate]] = defaultdict(list)
    job.selected = []
    selected_keys: set[_Inode] = set()
    job.needed = max(0, job.current_bytes - job.threshold)

    def extend_selection(rows_to_add: Sequence[_Candidate]) -> None:
        added_keys: dict[_Inode, None] = {}
        for row in rows_to_add:
            value = row[2]
            key = value.st_dev, value.st_ino
            aliases[key].append(row)
            added_keys[key] = None
        for key, rows in sorted(((key, aliases[key]) for key in added_keys),
                                key=lambda item: max(row[2].st_mtime_ns for row in item[1])):
            if key in job.protected:
                job.report["retained_protected_inodes"] += 1
            elif len(rows) != rows[0][2].st_nlink:
                job.report["retained_unknown_alias_inodes"] += 1
                diagnostics = job.report["retained_unknown_alias_diagnostics"]
                if len(diagnostics) < 5:
                    # 集計値だけでは外部hardlinkと同一候補pathの重複登録を区別できないため、拒否を維持したまま先頭例を記録する。
                    diagnostics.append({
                        "device": key[0],
                        "inode": key[1],
                        "st_nlink": rows[0][2].st_nlink,
                        "candidate_row_count": len(rows),
                        "unique_path_count": len({row[1] for row in rows}),
                        "paths": [str(row[1].relative_to(job.target)) for row in rows[:5]],
                    })
            elif job.report["estimated_candidate_bytes"] < job.needed:
                closure = _incremental_index_closure(
                    rows, aliases, job.incremental_sessions, job.incremental_indexes, job.incremental_members, job.protected,
                    set(job.retained_cache_files),
                    job.owned_members,
                )
                if closure is None:
                    job.report["retained_unknown_entries"] += len(rows)
                    continue
                touches_retained_profile = any(
                    row[0] in job.retained_profiles for closed_rows in closure.values() for row in closed_rows
                )
                if (touches_retained_profile
                        and any(row[1] not in job.retained_session_files | job.owned_files
                                for closed_rows in closure.values() for row in closed_rows)):
                    job.report["retained_active_closures"] = job.report.get("retained_active_closures", 0) + 1
                    continue
                for closed_key, closed_rows in closure.items():
                    if closed_key not in selected_keys:
                        selected_keys.add(closed_key)
                        job.selected.extend(closed_rows)
                        job.report["estimated_candidate_bytes"] += closed_rows[0][2].st_blocks * 512

    extend_selection(job.candidates)
    if job.report["estimated_candidate_bytes"] < job.needed and job.selected_cache_collect is not None:
        job.selected_cache_collect()
        extend_selection(job.selected_cache_old_rows)
        if job.report["estimated_candidate_bytes"] < job.needed:
            # 最新cacheは要求cleanup goalへ届かない時だけ候補にし、成果物とwork-productsは保持する。
            extend_selection(job.selected_cache_latest_rows)
    # 欠落objectを指す旧indexを先に外し、中断時も残indexからの再利用を防ぐ。
    job.selected.sort(key=lambda row: 0 if row[1] in job.incremental_sessions and row[1].name == "dep-graph.bin"
                  else 1 if row[1] in job.incremental_sessions and row[1].name in INCREMENTAL_INDEX_NAMES else 2)
    job.report["candidate_paths"] = [str(row[1].relative_to(job.target)) for row in job.selected]


def check_selection(job: Eviction) -> tuple[int, EvictionReport] | None:
    if job.auxiliary_profiles and any(
        row[0] not in job.auxiliary_profiles or row[1] not in job.retained_session_files | job.owned_files
        for row in job.selected
    ):
        raise RuntimeError("auxiliary-only selection escaped verified closed incremental sessions")
    if job.retained_profiles and job.report["estimated_candidate_bytes"] < job.needed:
        partial_alias_units = (
            job.library_alias_ownership is not None
            and any(path in job.library_alias_files for _, path, _ in job.selected)
        )
        if not partial_alias_units:
            raise RuntimeError("insufficient closed inactive artifact capacity; active profiles retained")
    selected_incremental_files = {row[1] for row in job.selected} & job.retained_session_files
    job.selected_sessions = {job.retained_session_for_file[path] for path in selected_incremental_files}
    job.affected = {row[0] for row in job.selected if row[1] not in job.retained_session_files | job.owned_files}
    if job.auxiliary_profiles and job.affected:
        raise RuntimeError("auxiliary-only selection cannot invalidate profile fingerprints")
    fp_aliases = Counter((value.st_dev, value.st_ino)
                         for profile, _, files, _ in job.fingerprints if profile in job.affected
                         for _, value in files)
    for profile, fp, files, directories in job.fingerprints:
        if profile not in job.affected:
            continue
        for _path, value in files:
            key = value.st_dev, value.st_ino
            if key in job.protected or fp_aliases[key] != value.st_nlink:
                raise RuntimeError("fingerprint protected or unknown alias; artifacts retained")
        current_files, current_directories = _fingerprint_files(fp, job.device)
        if ([(path, _stamp(value)) for path, value in files]
                != [(path, _stamp(value)) for path, value in current_files]
                or directories != current_directories):
            raise RuntimeError("fingerprint closure changed")
    job.descriptors.update((path, descriptor) for path, descriptor, _ in job.held)
    job.identities.update((path, identity) for path, _, identity in job.held)
    job.root_checks.extend(row for row in job.held if row[0] not in job.incremental_descendants)
    job.standard_selected = [row for row in job.selected if row[1] not in job.retained_session_files | job.owned_files]
    if job.library_alias_ownership is not None:
        for _, path, value in job.selected:
            if _stamp(cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[path.parent], path.name, job.device)) != _stamp(value):
                raise RuntimeError("library alias selected physical input changed")
    for _, path, value in job.standard_selected:
        if _stamp(cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[path.parent], path.name, job.device)) != _stamp(value):
            raise RuntimeError("artifact changed before staging")
    for path, names in job.namespaces:
        if sorted(os.listdir(job.descriptors[path])) != names:
            raise RuntimeError("artifact namespace changed before staging")
    # 最初のrename/unlink前にfull input/tool検証を行い、admission境界を閉じる。
    verify_roots(job, full=True)
    if job.library_alias_ownership is not None and job.library_alias_ownership.debug_objects is not None:
        job.library_alias_ownership.debug_objects.validate_selection(frozenset(path for _, path, _ in job.selected))
    if job.dry_run or not job.selected:
        return 0, job.report
    for reference, value in job.protected_snapshots:
        if _stamp(_reference_metadata(reference, job.device)) != _stamp(value):
            raise RuntimeError("protected reference identity changed")
    for _, path, value in job.selected:
        if _stamp(cargo_capacity_guard_lock_paths._metadata_at(job.descriptors[path.parent], path.name, job.device)) != _stamp(value):
            raise RuntimeError("selected artifact changed before staging")
    verify_roots(job)
    return None

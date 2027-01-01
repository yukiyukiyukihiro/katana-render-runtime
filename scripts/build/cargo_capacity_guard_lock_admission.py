from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from cargo_capacity_guard_lock_context import Eviction
from cargo_capacity_guard_lock_paths import (
    _fingerprint_files, _profiles, _reference_metadata, retained_profile_paths,
)


def admit_eviction(job: Eviction) -> None:
    job.device = job.target.lstat().st_dev
    job.retained_profiles = retained_profile_paths(job.target, job.retained_profiles)
    job.auxiliary_only_profiles = retained_profile_paths(job.target, job.auxiliary_only_profiles)
    job.selected_package_profiles = retained_profile_paths(job.target, job.selected_package_profiles)
    if "build_script_build-" in job.unselected_incremental_prefixes:
        raise RuntimeError("custom-build incremental namespace must remain retained")
    if job.selected_package_profiles and (
        not (job.unselected_incremental_prefixes or job.build_script_ownership is not None
             or job.library_alias_ownership is not None)
        or not set(job.selected_package_profiles).issubset(job.retained_profiles)
        or job.epoch is None or job.epoch.input_check is None
    ):
        raise RuntimeError("selected package cleanup requires bound metadata inputs and retained profiles")
    if job.unselected_incremental_prefixes and not job.selected_package_profiles:
        raise RuntimeError("unselected namespaces require verified selected package profiles")
    if job.build_script_ownership is not None and (
        job.build_script_ownership.target != job.target
        or job.build_script_ownership.profile not in job.selected_package_profiles
        or job.epoch is None or job.epoch.input_check is not job.build_script_ownership.verify
        or not job.protected_refs
    ):
        raise RuntimeError("orphan build-script cleanup requires bound selected metadata and protected consumers")
    if job.selected_cache_ownership is not None and (
        job.selected_cache_ownership.target != job.target
        or job.selected_cache_ownership.profile not in job.selected_package_profiles
        or job.epoch is None or job.epoch.input_check is not job.selected_cache_ownership.verify
        or job.library_alias_ownership is None and (job.build_script_ownership is None
            or job.selected_cache_ownership.verify is not job.build_script_ownership.verify)
        or job.library_alias_ownership is not None and job.selected_cache_ownership is not job.library_alias_ownership.cache
        or not job.protected_refs
    ):
        raise RuntimeError("selected cache cleanup requires a bound selected host and protected consumers")
    if job.library_alias_ownership is not None and (
        job.library_alias_ownership.target != job.target
        or job.library_alias_ownership.target / "debug" not in job.selected_package_profiles
        or job.epoch is None or job.epoch.input_check is not job.library_alias_ownership.verify
        or not job.protected_refs or job.build_script_ownership is not None
        or job.selected_cache_ownership is not job.library_alias_ownership.cache
    ):
        raise RuntimeError("library alias cleanup requires bound classifiers and protected consumers")
    if job.auxiliary_only_profiles:
        if job.protected_refs:
            raise RuntimeError("auxiliary-only cleanup requires an empty protected reference set")
        if not set(job.auxiliary_only_profiles).issubset(job.retained_profiles):
            raise RuntimeError("auxiliary-only profiles must be validated retained build profiles")
        # 手動指定では許可せず、入口で検証したビルド情報だけを補助キャッシュ整理の根拠にする。
        job.retained_profiles = job.auxiliary_only_profiles
    job.auxiliary_profiles = job.selected_package_profiles or job.auxiliary_only_profiles
    if job.retained_profiles:
        job.report["retained_profiles"] = [str(path.relative_to(job.target)) for path in job.retained_profiles]
    if not job.protected_refs and not job.auxiliary_profiles:
        raise RuntimeError("exact protected consumer references are required; artifacts retained")
    job.profile_paths = list(job.auxiliary_profiles) if job.auxiliary_profiles else _profiles(job.target)
    job.protected = set()
    job.protected_snapshots = []
    for reference in job.protected_refs:
        reference_path = Path(reference)
        if job.library_alias_ownership is not None and reference_path.is_dir():
            if (reference_path.resolve() != reference_path or reference_path.is_symlink()
                    or not reference_path.is_relative_to(job.target)):
                raise RuntimeError("library alias protected directory is not canonical")
            ref_files, ref_dirs = _fingerprint_files(reference_path, job.device)
            job.protected_directory_snapshots.append((reference_path, ref_files, ref_dirs))
            job.protected.update((v.st_dev, v.st_ino) for _, v in ref_files)
            job.protected_snapshots.extend(ref_files)
            continue
        value = _reference_metadata(Path(reference), job.device)
        job.protected.add((value.st_dev, value.st_ino))
        job.protected_snapshots.append((Path(reference), value))
    job.candidates = []
    job.fingerprints = []
    job.namespaces = []
    job.incremental_descendants = set()
    job.incremental_sessions = {}
    job.incremental_indexes = defaultdict(dict)
    job.incremental_members = defaultdict(list)
    if any(not isinstance(prefix, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*-", prefix)
           for prefix in (*job.incremental_prefixes, *job.inactive_prefixes, *job.unselected_incremental_prefixes)):
        raise RuntimeError("invalid incremental crate prefix")

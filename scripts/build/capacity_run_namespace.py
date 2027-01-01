from __future__ import annotations
import capacity_build_profile
import capacity_check_domain
import capacity_cleanup_policy
import capacity_target
import capacity_values

import os
from pathlib import Path
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
)
from cargo_capacity_guard_lock import (retained_profile_paths)
import cargo_capacity_guard_state as capacity_state

from capacity_policy import DEFAULT_FACTOR
from capacity_references import collect_protected_references
from capacity_run import CapacityRun
from capacity_values import _object, _text


def _namespace(job: CapacityRun) -> None:
    job.expected_state_sha256 = None if job.expected_value is None else _text(job.expected_value, "expected capacity state SHA256")
    job.protected_refs = collect_protected_references(
        getattr(job.args, "protected_ref", []),
        os.environ.get("CARGO_CAPACITY_PROTECTED_REFS"),
        allow_empty_environment=job.coverage_value is not None,
    )
    job.root = capacity_values._root()
    if job.require_capacity:
        canonical_target = job.root / "target"
        canonical_state = job.root / capacity_state.REFERENCE_STATE_PATH
        configured_factor = float(os.environ.get("CARGO_CAPACITY_FACTOR", str(DEFAULT_FACTOR)))
        if (not isinstance(job.args.target, str) or not isinstance(job.args.state, str)
                or Path(job.args.target).resolve() != canonical_target or job.args.target_dir is not None
                or Path(job.args.state).resolve() != canonical_state or job.args.factor != DEFAULT_FACTOR
                or configured_factor != DEFAULT_FACTOR):
            raise RuntimeError("--require-capacity requires the canonical root, target, state, and factor")
    if job.args.target and job.args.target_dir:
        raise RuntimeError("--target and --target-dir cannot be combined")
    job.incremental_prefixes = []
    retained_args = getattr(job.args, "retain_profile", [])
    job.build_profile = getattr(job.args, "retain_build_profile", None)
    job.verified_build_profiles = ()
    job.check_input_check = None
    if job.build_profile is not None:
        capacity_build_profile.validate_build_profile(job.build_profile, job.args.command)
        capacity_build_profile.validate_build_selection(job.root)
        capacity_build_profile.validate_build_executable(job.root, job.args.command)
    job.check_enabled = job.check_value is not None
    job.inactive_prefixes = [] if retained_args or job.build_profile is not None or job.check_enabled else None
    job.build_metadata = {} if job.build_profile is not None or job.check_enabled else None
    if job.native_enabled:
        job.target = capacity_target.resolve_target(job.root, job.args.target_dir or job.args.target, job.incremental_prefixes,
                                job.inactive_prefixes, job.build_metadata, metadata_timeout=120)
    else:
        job.target = capacity_target.resolve_target(job.root, job.args.target_dir or job.args.target, job.incremental_prefixes, job.inactive_prefixes, job.build_metadata)
    job.retained_profiles = retained_profile_paths(job.target, retained_args)
    if job.build_profile is not None:
        job.verified_build_profiles = capacity_build_profile.current_build_profiles(job.target, job.build_metadata, job.build_profile)
        job.retained_profiles += job.verified_build_profiles
        job.retained_profiles = tuple(dict.fromkeys(job.retained_profiles))
    if job.check_enabled:
        canonical_target = job.root / "target"
        if (job.args.target not in (None, str(canonical_target))
                or job.args.target_dir not in (None, str(canonical_target))):
            raise RuntimeError("check domain requires the canonical aggregate target")
        check_metadata, job.check_input_check = capacity_check_domain.check_domain_selection(
            job.root, job.target, _text(job.check_value, "check domain"), job.args.command, os.environ,
        )
        root_metadata = _object(job.build_metadata, "root Cargo metadata")
        if (check_metadata.get("target_directory") != root_metadata.get("target_directory")
                or check_metadata.get("build_directory") != root_metadata.get("build_directory")):
            raise RuntimeError("check domain metadata differs from resolved root Cargo target")
        job.verified_build_profiles = capacity_build_profile.current_build_profiles(job.target, root_metadata, "debug")
        job.retained_profiles = tuple(dict.fromkeys((*job.retained_profiles, *job.verified_build_profiles)))
    job.auxiliary_only_profiles = (
        job.verified_build_profiles
        if job.verified_build_profiles and not job.protected_refs and job.coverage_value is None
        else ()
    )
    job.unselected_prefixes = []
    job.selected_input_check = job.check_input_check
    ownership: list[BuildScriptOwnership] = []
    selected_caches: list[SelectedCacheOwnership] = []
    if job.verified_build_profiles and job.build_profile == "debug" and job.coverage_value is None:
        job.unselected_prefixes, job.selected_input_check = capacity_cleanup_policy.selected_package_cleanup(
            job.root, job.target, job.args.command, _object(job.build_metadata, "retained build metadata"),
            ownership.append if job.protected_refs else None,
            selected_caches.append if job.protected_refs else None,
        )
    if len(ownership) > 1 or len(selected_caches) > 1:
        raise RuntimeError("selected host ownership capture is ambiguous")
    job.owned_scripts = ownership[0] if ownership else None
    job.selected_cache = selected_caches[0] if selected_caches else None
    job.selected_package_profiles = job.verified_build_profiles if job.unselected_prefixes or job.owned_scripts else ()
    job.library_alias = None

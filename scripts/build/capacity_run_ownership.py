from __future__ import annotations
import cargo_capacity_guard_library_alias_ownership

import os
import math
import shutil
import time
from pathlib import Path
import cargo_capacity_guard_state as capacity_state

from capacity_coverage import coverage_selection
from capacity_policy import DEFAULT_FACTOR
from capacity_root_coverage import coverage_diagnostic_selection
from capacity_run import CapacityRun
from capacity_tools import library_alias_cargo_command
from capacity_values import _object, _text


def _ownership(job: CapacityRun) -> None:
    if getattr(job.args, "library_alias_cache", False):
        cargo_token = library_alias_cargo_command(job.args.command)
        if (job.build_profile != "debug" or not job.protected_refs or job.native_enabled
                or job.coverage_value is not None or job.owned_scripts is not None or job.selected_cache is not None
                or job.args.factor != DEFAULT_FACTOR
                or float(os.environ.get("CARGO_CAPACITY_FACTOR", job.args.factor)) != DEFAULT_FACTOR
                or os.name == "nt"):
            raise RuntimeError("library alias cache requires the canonical retained CLI build and consumers")
        cargo = shutil.which(cargo_token)
        if cargo is None:
            raise RuntimeError("library alias canonical Cargo is unavailable")
        job.library_alias = cargo_capacity_guard_library_alias_ownership.create_library_alias_ownership(
            job.root, job.target, _object(job.build_metadata, "library alias metadata"), cargo,
            job.root / "tmp/quality/capacity-library-alias-queries" / str(time.time_ns()),
            metadata_only=job.metadata_only_alias_cache,
            archives_only=job.archives_only_alias_cache,
        )
        job.selected_input_check = job.library_alias.verify
        job.selected_cache = job.library_alias.cache
        job.selected_package_profiles = job.verified_build_profiles
    job.state_path = Path(job.args.state or job.root / capacity_state.REFERENCE_STATE_PATH)
    if job.state_path.is_symlink():
        raise RuntimeError(f"refusing symlink state: {job.state_path}")
    job.factor = float(os.environ.get("CARGO_CAPACITY_FACTOR", job.args.factor))
    if not math.isfinite(job.factor) or job.factor <= 1.0:
        raise RuntimeError("capacity factor must be finite and greater than 1")
    job.coverage = None
    job.coverage_diagnostic_inputs = None
    if job.coverage_diagnostic:
        job.coverage_diagnostic_inputs = coverage_diagnostic_selection(job.root, job.target, job.args.command, os.environ)
    elif job.coverage_value is not None:
        job.coverage = coverage_selection(
            job.root, job.target, _text(job.coverage_value, "coverage domain"), job.args.command, os.environ,
            collection=job.coverage_collection,
        )
    if (job.coverage is not None or job.coverage_diagnostic_inputs is not None) and (
            job.state_path != job.root / capacity_state.REFERENCE_STATE_PATH or job.factor != DEFAULT_FACTOR):
        raise RuntimeError("coverage requires the canonical state and existing capacity factor")
    job.lock_path = job.root / "tmp/.cargo-capacity-guard.lock"
    job.lock_path.parent.mkdir(parents=True, exist_ok=True)

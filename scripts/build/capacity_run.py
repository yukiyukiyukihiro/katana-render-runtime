from __future__ import annotations

import argparse
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
)
from cargo_capacity_guard_library_alias_ownership import LibraryAliasOwnership
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from native_observation_metadata import Admission
from capacity_policy import JsonObject


class CapacityRun:
    admission_state_before: tuple[int, int, str] | None
    archives_only_alias_cache: bool
    args: argparse.Namespace
    auxiliary_only_profiles: tuple[Path, ...]
    baseline_eligible: bool
    build_metadata: JsonObject | None
    build_profile: str | None
    check_enabled: bool
    check_input_check: Callable[[], None] | None
    check_value: object
    coverage: tuple[str, Path] | None
    coverage_collection: bool
    coverage_diagnostic: bool
    coverage_diagnostic_inputs: tuple[str, Path] | None
    coverage_report: bool
    coverage_value: object
    expected_state_sha256: None | str
    expected_value: object
    factor: float
    inactive_prefixes: list[str] | None
    incremental_prefixes: list[str]
    library_alias: LibraryAliasOwnership | None
    lock_path: Path
    metadata_only_alias_cache: bool
    native_admission: Admission
    native_enabled: bool
    native_root: Path
    owned_scripts: BuildScriptOwnership | None
    protected_refs: list[str]
    removed: list[str]
    report: JsonObject
    require_capacity: bool
    retained_profiles: tuple[Path, ...]
    retained_root_collection: bool
    root: Path
    selected_cache: SelectedCacheOwnership | None
    selected_input_check: Callable[[], None] | None
    selected_package_profiles: tuple[Path, ...]
    state_path: Path
    target: Path
    unselected_prefixes: list[str]
    verified_build_profiles: tuple[Path, ...]

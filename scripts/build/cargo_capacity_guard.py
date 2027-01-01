#!/usr/bin/env python3
"""Run a Cargo command while guarding the repository's real target directory.

The guard records one successful build's target size and only removes rebuild
state after the measured target exceeds the configured multiple of that fixed
baseline.  It never follows a symlink target and refuses to clean while a
process appears to use the target.
"""
from __future__ import annotations
import cargo_capacity_guard_lock

import argparse
import os
import sys

from capacity_baseline import (
    inspect as inspect, load_state as load_state, save_state as save_state,
    state_identity as state_identity,
    validate_recorded_baseline as validate_recorded_baseline,
)
from capacity_build_profile import (
    current_build_profiles as current_build_profiles,
    validate_build_executable as validate_build_executable,
    validate_build_profile as validate_build_profile,
    validate_build_selection as validate_build_selection,
    workspace_incremental_prefixes as workspace_incremental_prefixes,
)
from capacity_check_command import (
    _check_domain_command as _check_domain_command,
    _verify_check_domain_tool_pins as _verify_check_domain_tool_pins,
)
from capacity_check_domain import (
    check_domain_retained_profiles as check_domain_retained_profiles,
    check_domain_selection as check_domain_selection,
)
from capacity_cleanup_policy import (
    _cargo_configuration as _cargo_configuration,
    selected_namespace_supported as selected_namespace_supported,
    selected_package_cleanup as selected_package_cleanup,
)
from capacity_cleanup_result import (
    _safe_incomplete_cleanup_below_hardcap as _safe_incomplete_cleanup_below_hardcap,
    record_cleanup_result as record_cleanup_result,
)
from capacity_coverage import coverage_selection as coverage_selection
from capacity_coverage_selection import (
    _validate_test_only_coverage_scope as _validate_test_only_coverage_scope,
)
from capacity_coverage_storage import (
    _coverage_stamp as _coverage_stamp,
    _retire_root_coverage_siblings as _retire_root_coverage_siblings,
    coverage_cleanup_preflight as coverage_cleanup_preflight,
)
from capacity_incremental import (
    cargo_configuration_paths as cargo_configuration_paths,
    runtime_incremental_prefixes as runtime_incremental_prefixes,
    selected_package_incremental_prefixes as selected_package_incremental_prefixes,
)
from capacity_input_identity import _selected_input_check as _selected_input_check
from capacity_nextest import _unwrap_cargo as _unwrap_cargo, nextest_tool_version as nextest_tool_version
from capacity_policy import (
    CANONICAL_UUID_RE as CANONICAL_UUID_RE, CAPACITY_METRIC as CAPACITY_METRIC,
    CAPACITY_METRIC_VERSION as CAPACITY_METRIC_VERSION, CHECK_DOMAINS as CHECK_DOMAINS,
    CLIPPY_DENY_FLAGS as CLIPPY_DENY_FLAGS,
    COVERAGE_DIAGNOSTIC_DOMAINS as COVERAGE_DIAGNOSTIC_DOMAINS,
    COVERAGE_DOMAINS as COVERAGE_DOMAINS,
    COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX as COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX,
    DEFAULT_FACTOR as DEFAULT_FACTOR, DIAGNOSTIC_PROFILE_RE as DIAGNOSTIC_PROFILE_RE,
    JsonObject as JsonObject, RETRY_PROFILE_RE as RETRY_PROFILE_RE,
    SWIFTPM_COVERAGE_TARGETS as SWIFTPM_COVERAGE_TARGETS,
    SWIFTPM_RELEASE_LIBRARIES as SWIFTPM_RELEASE_LIBRARIES,
)
from capacity_references import collect_protected_references as collect_protected_references
from capacity_root_coverage import (
    _root_coverage_commands as _root_coverage_commands,
    _validate_root_test_only_scope as _validate_root_test_only_scope,
    coverage_diagnostic_selection as coverage_diagnostic_selection,
)
from capacity_run import CapacityRun as CapacityRun
from capacity_run_admit import _admit
from capacity_run_cleanup import _cleanup
from capacity_run_execution import _execution
from capacity_run_namespace import _namespace
from capacity_run_ownership import _ownership
from capacity_run_request import _request
from capacity_swiftpm import (
    _swiftpm_release_alias_stat as _swiftpm_release_alias_stat, size_bytes as size_bytes,
)
from capacity_target import resolve_target as resolve_target
from capacity_tools import (
    coverage_tool_version as coverage_tool_version,
    library_alias_cargo_command as library_alias_cargo_command,
)
from capacity_values import (
    _array as _array, _integer as _integer, _number as _number, _object as _object,
    _root as _root, _text as _text, _write_text as _write_text,
)
from capacity_values import _progress_logging


def run(args: argparse.Namespace) -> int:
    job = CapacityRun()
    job.args = args
    _request(job)
    _namespace(job)
    _ownership(job)
    with cargo_capacity_guard_lock.GuardLock(job.lock_path):
        _admit(job)
        _cleanup(job)
        return _execution(job)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target")
    parser.add_argument("--target-dir")
    parser.add_argument("--root")
    parser.add_argument("--state")
    parser.add_argument("--expected-state-sha256")
    coverage_modes = parser.add_mutually_exclusive_group()
    coverage_modes.add_argument("--coverage-domain", choices=COVERAGE_DOMAINS)
    coverage_modes.add_argument("--coverage-collection-domain", choices=COVERAGE_DOMAINS)
    coverage_modes.add_argument("--coverage-diagnostic-domain", choices=COVERAGE_DIAGNOSTIC_DOMAINS)
    parser.add_argument("--check-domain", choices=CHECK_DOMAINS, action="append")
    parser.add_argument("--factor", type=float, default=DEFAULT_FACTOR)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--progress", action="store_true",
                        help="write Cargo capacity guard progress to stderr")
    parser.add_argument("--require-capacity", action="store_true",
                        help="require safe capacity admission for a no-child invocation")
    parser.add_argument("--library-alias-cache", action="store_true")
    alias_modes = parser.add_mutually_exclusive_group()
    alias_modes.add_argument("--library-alias-cache-metadata-only", action="store_true",
                             help="use Cargo-owned metadata and selected-cache candidates without Mach-O object eviction")
    alias_modes.add_argument("--library-alias-cache-archives-only", action="store_true",
                             help="admit only LLVM-verified Cargo rlib archives")
    parser.add_argument("--print-json", action="store_true")
    parser.add_argument("--protected-ref", action="append", default=[])
    parser.add_argument("--retain-profile", action="append", default=[],
                        help="retain active Cargo output/build profile; authorize inactive workspace incremental closure")
    parser.add_argument("--retain-build-profile", choices=("debug", "release"),
                        help="retain existing metadata output/build profiles for a same-environment Cargo build")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if len(args.check_domain or []) > 1:
        print("check domain must be declared once", file=sys.stderr)
        return 2
    args.check_domain = args.check_domain[0] if args.check_domain else None
    if args.root:
        os.environ["CARGO_CAPACITY_GUARD_ROOT"] = args.root
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    try:
        with _progress_logging(args.progress):
            return run(args)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

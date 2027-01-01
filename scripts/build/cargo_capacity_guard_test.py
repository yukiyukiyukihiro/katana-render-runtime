from __future__ import annotations
import unittest
import capacity_guard_cases_native_windows as native_windows
import capacity_guard_cases_profile_locks as profile_locks
import capacity_guard_cases_release_swiftpm as release_swiftpm
import capacity_guard_cases_alias_cleanup as alias_cleanup
import capacity_guard_cases_alias_unknown as alias_unknown
import capacity_guard_cases_fingerprint_unknown as fingerprint_unknown
import capacity_guard_cases_leaf_source as leaf_source
import capacity_guard_cases_command_cleanup as command_cleanup
import capacity_guard_cases_capacity_uncalibrated as capacity_uncalibrated
import capacity_guard_cases_cleanup_shortfall as cleanup_shortfall
import capacity_guard_cases_capacity_require as capacity_require
import capacity_guard_cases_baseline_build as baseline_build
import capacity_guard_cases_target_are as target_are
import capacity_guard_cases_verified_auxiliary as verified_auxiliary
import capacity_guard_cases_unverified_profile as unverified_profile
import capacity_guard_cases_verified_build as verified_build
import capacity_guard_cases_retained_profile as retained_profile
import capacity_guard_cases_profile_retained as profile_retained
import capacity_guard_cases_incremental_protected as incremental_protected
import capacity_guard_cases_incremental_cli as incremental_cli
import capacity_guard_cases_selected_collision as selected_collision
import capacity_guard_cases_baseline_custom as baseline_custom
import capacity_guard_cases_capture_metadata as capture_metadata
import capacity_guard_cases_selected_cache as selected_cache
import capacity_guard_cases_outputs_selected as outputs_selected
import capacity_guard_cases_metadata_cache as metadata_cache
import capacity_guard_cases_actual_rustc as actual_rustc
import capacity_guard_cases_library_alias_environment_boundary_unit as library_alias_environment_boundary_unit
import capacity_guard_cases_guard_json_boundary_unit as guard_json_boundary_unit
import capacity_guard_cases_expected_state_binding_unit as expected_state_binding_unit
import capacity_guard_cases_root_coverage as root_coverage
import capacity_guard_cases_performance_collection as performance_collection
import capacity_guard_cases_coverage_collection as coverage_collection
import capacity_guard_cases_root_fixed as root_fixed
import capacity_guard_cases_coverage_soft as coverage_soft
import capacity_guard_cases_coverage_tool as coverage_tool
import capacity_guard_cases_coverage_preflight as coverage_preflight
import capacity_guard_cases_progress_logging_cli_unit as progress_logging_cli_unit


class GuardTests(
    native_windows.NativeWindowsCases,
    profile_locks.ProfileLocksCases,
    release_swiftpm.ReleaseSwiftpmCases,
    alias_cleanup.AliasCleanupCases,
    alias_unknown.AliasUnknownCases,
    fingerprint_unknown.FingerprintUnknownCases,
    leaf_source.LeafSourceCases,
    command_cleanup.CommandCleanupCases,
    capacity_uncalibrated.CapacityUncalibratedCases,
    cleanup_shortfall.CleanupShortfallCases,
    capacity_require.CapacityRequireCases,
    baseline_build.BaselineBuildCases,
    target_are.TargetAreCases,
    verified_auxiliary.VerifiedAuxiliaryCases,
    unverified_profile.UnverifiedProfileCases,
    verified_build.VerifiedBuildCases,
    retained_profile.RetainedProfileCases,
    profile_retained.ProfileRetainedCases,
    incremental_protected.IncrementalProtectedCases,
    incremental_cli.IncrementalCliCases,
    selected_collision.SelectedCollisionCases,
    baseline_custom.BaselineCustomCases,
    capture_metadata.CaptureMetadataCases,
    selected_cache.SelectedCacheCases,
    outputs_selected.OutputsSelectedCases,
    metadata_cache.MetadataCacheCases,
    actual_rustc.ActualRustcCases,
):
    pass


class LibraryAliasEnvironmentBoundaryUnitTests(
    library_alias_environment_boundary_unit.LibraryAliasEnvironmentBoundaryUnitCases,
):
    pass


class GuardJsonBoundaryUnitTests(guard_json_boundary_unit.GuardJsonBoundaryUnitCases):
    pass


class ExpectedStateBindingUnitTests(expected_state_binding_unit.ExpectedStateBindingUnitCases):
    pass


class CoverageDomainUnitTests(
    root_coverage.RootCoverageCases,
    performance_collection.PerformanceCollectionCases,
    coverage_collection.CoverageCollectionCases,
    root_fixed.RootFixedCases,
    coverage_soft.CoverageSoftCases,
    coverage_tool.CoverageToolCases,
    coverage_preflight.CoveragePreflightCases,
):
    pass


class ProgressLoggingCliUnitTests(progress_logging_cli_unit.ProgressLoggingCliUnitCases):
    pass


if __name__ == "__main__":
    unittest.main()

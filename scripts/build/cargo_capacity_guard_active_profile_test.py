from __future__ import annotations
import os
import unittest
import capacity_active_profile_cases_active_profile as active_profile
import capacity_active_profile_cases_owned_build_script_native as owned_build_script_native
import capacity_active_profile_cases_selected_cache_native as selected_cache_native
import capacity_active_profile_cases_active_profile_boundary_unit as active_profile_boundary_unit


@unittest.skipIf(os.name == "nt", "POSIX native locking and allocated-byte fixtures")
class ActiveProfileTests(active_profile.ActiveProfileCases):
    pass


@unittest.skipIf(os.name == "nt", "POSIX native lock and allocated-byte Cargo fixture")
class OwnedBuildScriptNativeTests(owned_build_script_native.OwnedBuildScriptNativeCases):
    pass


@unittest.skipIf(os.name == "nt", "POSIX native session locking and allocated-byte Cargo fixture")
class SelectedCacheNativeTests(selected_cache_native.SelectedCacheNativeCases):
    pass


class ActiveProfileBoundaryUnitTests(active_profile_boundary_unit.ActiveProfileBoundaryUnitCases):
    pass


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations
import os
import unittest
import capacity_build_profile_cases_build_profile as build_profile
import capacity_build_profile_cases_clippy_recipes as clippy_recipes
import capacity_build_profile_cases_environment_explicit as environment_explicit
import capacity_build_profile_cases_metadata_epoch as metadata_epoch
import capacity_build_profile_cases_version_physical as version_physical


@unittest.skipIf(os.name == "nt", "POSIX allocated-byte fixture")
class BuildProfileTests(build_profile.BuildProfileCases):
    pass


class CheckDomainTests(
    clippy_recipes.ClippyRecipesCases,
    environment_explicit.EnvironmentExplicitCases,
    metadata_epoch.MetadataEpochCases,
    version_physical.VersionPhysicalCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

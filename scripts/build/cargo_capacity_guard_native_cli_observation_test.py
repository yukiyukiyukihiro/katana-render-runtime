from __future__ import annotations
import unittest
import capacity_native_cli_observation_cases_controlled_process as controlled_process
import capacity_native_cli_observation_cases_just_request as just_request
import capacity_native_cli_observation_cases_metadata_cargo as metadata_cargo
import capacity_native_cli_observation_cases_capacity_spawn as capacity_spawn
import capacity_native_cli_observation_cases_capacity_post as capacity_post


class NativeObservationTests(
    controlled_process.ControlledProcessCases,
    just_request.JustRequestCases,
    metadata_cargo.MetadataCargoCases,
    capacity_spawn.CapacitySpawnCases,
    capacity_post.CapacityPostCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

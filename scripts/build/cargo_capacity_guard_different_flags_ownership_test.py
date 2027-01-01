from __future__ import annotations
import unittest
import capacity_different_flags_ownership_cases_metadata_sweep as metadata_sweep
import capacity_different_flags_ownership_cases_object_sweep as object_sweep


class DifferentFlagsOwnershipTests(metadata_sweep.MetadataSweepCases,
    object_sweep.ObjectSweepCases):
    pass


if __name__ == "__main__":
    unittest.main()

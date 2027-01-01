from __future__ import annotations
import unittest
import capacity_build_script_ownership_cases_owner_leaf as owner_leaf
import capacity_build_script_ownership_cases_partial_purge as partial_purge


class BuildScriptOwnershipTests(owner_leaf.OwnerLeafCases,
    partial_purge.PartialPurgeCases):
    pass


if __name__ == "__main__":
    unittest.main()

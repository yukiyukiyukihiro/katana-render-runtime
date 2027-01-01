from __future__ import annotations
import unittest
import capacity_build_selection_cases_rejected_target as rejected_target
import capacity_build_selection_cases_child_cargo as child_cargo


class BuildSelectionTests(rejected_target.RejectedTargetCases,
    child_cargo.ChildCargoCases):
    pass


if __name__ == "__main__":
    unittest.main()

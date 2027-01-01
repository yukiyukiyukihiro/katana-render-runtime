from __future__ import annotations
import unittest
import performance_reference_cases_selection_active as selection_active
import performance_reference_cases_reference_history as reference_history
import performance_reference_cases_loader_preserves as loader_preserves
import performance_reference_cases_loader as loader


class ActiveReferenceTest(
    selection_active.SelectionActiveCases,
    reference_history.ReferenceHistoryCases,
):
    pass


class ReferenceParentProofTest(loader_preserves.LoaderPreservesCases,
    loader.LoaderCases):
    pass


if __name__ == "__main__":
    unittest.main()

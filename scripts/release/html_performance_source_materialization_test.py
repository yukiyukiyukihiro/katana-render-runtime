from __future__ import annotations
import performance_source_materialization_cases_source_selected as source_selected
import performance_source_materialization_cases_tree_unsupported as tree_unsupported


class HistoricalSourceMaterializationTest(
    source_selected.SourceSelectedCases,
    tree_unsupported.TreeUnsupportedCases,
):
    pass

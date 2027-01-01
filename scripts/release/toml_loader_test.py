from __future__ import annotations
import unittest
import toml_loader_cases_selected_external as selected_external
import toml_loader_cases_consumers_cached as consumers_cached
import toml_loader_cases_both_consumers as both_consumers


class TomlLoaderTest(
    selected_external.SelectedExternalCases,
    consumers_cached.ConsumersCachedCases,
    both_consumers.BothConsumersCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations
import unittest
import capacity_selected_cache_ownership_cases_drift_rejected as drift_rejected
import capacity_selected_cache_ownership_cases_binary_cache as binary_cache
import capacity_selected_cache_ownership_cases_alias_domain as alias_domain


class SelectedCacheOwnershipTest(
    drift_rejected.DriftRejectedCases,
    binary_cache.BinaryCacheCases,
    alias_domain.AliasDomainCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

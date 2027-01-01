from __future__ import annotations
import unittest
import native_coverage_local_anchor_cases_epoch_coverage as epoch_coverage
import native_coverage_local_anchor_cases_cacheable_anchor as cacheable_anchor


class NativeCoverageLocalAnchorTests(
    epoch_coverage.EpochCoverageCases,
    cacheable_anchor.CacheableAnchorCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

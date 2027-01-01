from __future__ import annotations
import unittest
import native_coverage_result_cli_cases_reports_cache as reports_cache
import native_coverage_result_cli_cases_context_local as context_local


class NativeCoverageResultCliTests(reports_cache.ReportsCacheCases,
    context_local.ContextLocalCases):
    pass


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations
import unittest
import native_coverage_result_cases_domains_reports as domains_reports
import native_coverage_result_cases_source_rejected as source_rejected


class NativeCoverageResultTests(
    domains_reports.DomainsReportsCases,
    source_rejected.SourceRejectedCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

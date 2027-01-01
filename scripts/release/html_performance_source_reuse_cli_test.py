from __future__ import annotations
import unittest
import performance_source_reuse_cli_cases_request_bind as request_bind
import performance_source_reuse_cli_cases_eligibility_v3 as eligibility_v3
import performance_source_reuse_cli_cases_query_dynamic as query_dynamic


class ReuseRequestTest(
    request_bind.RequestBindCases,
    eligibility_v3.EligibilityV3Cases,
    query_dynamic.QueryDynamicCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations
import unittest
import runtime_script_result_cases_fixed_identity as fixed_identity
import runtime_script_result_cases_junit_counts as junit_counts
import runtime_script_result_cases_receipt_anchor as receipt_anchor


class RuntimeScriptResultTests(
    fixed_identity.FixedIdentityCases,
    junit_counts.JunitCountsCases,
    receipt_anchor.ReceiptAnchorCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

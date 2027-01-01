from __future__ import annotations
import unittest
import runtime_script_producer_cases_failed as failed
import runtime_script_producer_cases_bun_real as bun_real
import runtime_script_producer_cases_run_profile as run_profile


class RuntimeScriptProducerTests(
    failed.FailedCases,
    bun_real.BunRealCases,
    run_profile.RunProfileCases,
):
    pass


if __name__ == "__main__":
    unittest.main()

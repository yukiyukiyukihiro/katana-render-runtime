from __future__ import annotations
import unittest
import update_performance_harness_lock_cases_update_harness as update_harness
import update_performance_harness_lock_cases_run_update as run_update


class UpdateHtmlPerformanceHarnessLockTest(update_harness.UpdateHarnessCases,
    run_update.RunUpdateCases):
    pass


if __name__ == "__main__":
    unittest.main()

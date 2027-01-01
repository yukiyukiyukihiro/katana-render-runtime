from __future__ import annotations
import argparse
import logging
from cargo_capacity_guard_debug_object_ownership import PROGRESS_LOGGER_NAME
import capacity_guard_cases_progress_logging_cli_unit_fixture


class ProgressLoggingCliUnitCases(capacity_guard_cases_progress_logging_cli_unit_fixture.ProgressLoggingCliUnitFixture):
    def test_progress_is_opt_in_and_uses_one_dedicated_stderr_handler(self) -> None:
        def report(_args: argparse.Namespace) -> int:
            logging.getLogger(PROGRESS_LOGGER_NAME).info("progress-row")
            print("final-output")
            return 0

        default = self._invoke([], report)
        self.assertEqual(default, (0, "final-output\n", "", "", ""))
        first = self._invoke(["--progress"], report)
        second = self._invoke(["--progress"], report)
        for result in (first, second):
            self.assertEqual(result[0:2], (0, "final-output\n"))
            self.assertEqual(result[2].count("progress-row"), 1)
            self.assertEqual(result[3:], ("", ""))

    def test_progress_logger_state_is_restored_when_run_raises(self) -> None:
        def fail(_args: argparse.Namespace) -> int:
            logging.getLogger(PROGRESS_LOGGER_NAME).info("before-error")
            raise RuntimeError("controlled failure")

        result = self._invoke(["--progress"], fail)
        self.assertEqual(result[0], 2)
        self.assertIn("before-error", result[2])
        self.assertIn("controlled failure", result[2])
        self.assertEqual(result[3:], ("", ""))

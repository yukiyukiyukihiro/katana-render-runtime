from __future__ import annotations
import native_coverage_local_anchor as local_anchor
from runtime_script_cache_cli_cases_support import PRODUCER
import runtime_script_cache_cli_cases_run_ensure_fixture


class EnsureFreshCases(runtime_script_cache_cli_cases_run_ensure_fixture.RunEnsureFixture):
    def test_ensure_recovers_corrupt_receipt_and_verifies_fresh_producer(self) -> None:
        report, verify_count, error = self.run_ensure_after_corrupt_receipt(None)

        self.assertIsNone(error)
        if report is None:
            self.fail("ensure did not recover the corrupt receipt")
        self.assertTrue(report["valid"])
        self.assertTrue(report["recovered"])
        self.assertEqual(verify_count, 2)

    def test_ensure_invalidates_fresh_anchor_when_postverify_fails(self) -> None:
        report, verify_count, error = self.run_ensure_after_corrupt_receipt("fresh receipt rejected")

        self.assertIsNone(report)
        self.assertEqual(verify_count, 2)
        self.assertEqual(error, "fresh receipt rejected")
        anchor_dir = self.git_directory() / local_anchor.DIRECTORY_NAME
        current = local_anchor._read(anchor_dir, PRODUCER)
        self.assertIsNotNone(current)
        self.assertEqual(current["state"] if current else None, "pending")

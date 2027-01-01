from __future__ import annotations
import subprocess
import tempfile
import unittest
from pathlib import Path
import native_coverage_local_anchor as local_anchor
import runtime_script_junit as junit
import runtime_script_junit_outputs as junit_outputs
import runtime_script_result as result
import runtime_script_result_verify as result_verify
from runtime_script_result_cases_support import EPOCH, IDENTITY_PARTS, JUNIT, current_junit_path


class ReceiptAnchorCases(unittest.TestCase):
    def test_receipt_anchor_reuse_and_output_tampering_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            subprocess.run(["git", "init", "--quiet"], cwd=repo, check=True)
            identity = result.build_identity(*IDENTITY_PARTS)
            producer = IDENTITY_PARTS[0]
            epoch = local_anchor.prepare(repo, producer, identity)
            self.assertIsNotNone(epoch)
            selected_epoch = epoch or ""
            report_relative = current_junit_path(producer, 1)
            report_path = repo / report_relative
            report_path.parent.mkdir(parents=True)
            report_path.write_bytes(JUNIT)
            receipt_path = repo / "tmp/quality/runtime-script-results" / f"{producer}.json"
            receipt = result.make_receipt(
                producer,
                identity,
                selected_epoch,
                [(report_relative, JUNIT)],
                0,
            )
            result.commit_receipt(repo, producer, identity, selected_epoch, receipt_path, receipt)
            self.assertEqual(
                result_verify.verify_receipt(repo, producer, identity, selected_epoch, receipt_path)["producer"],
                producer,
            )
            report_path.write_bytes(JUNIT + b" ")
            with self.assertRaises(result.RuntimeScriptResultError):
                result_verify.verify_receipt(repo, producer, identity, selected_epoch, receipt_path)
            report_path.write_bytes(JUNIT)
            receipt_path.write_bytes(receipt + b" ")
            with self.assertRaises(result.RuntimeScriptResultError):
                result_verify.verify_receipt(repo, producer, identity, epoch or "", receipt_path)

    def test_fresh_run_invalidates_prior_success_epoch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            subprocess.run(["git", "init", "--quiet"], cwd=repo, check=True)
            producer = IDENTITY_PARTS[0]
            identity = result.build_identity(*IDENTITY_PARTS)
            first_epoch = result.begin_fresh_run(repo, producer, identity)
            self.assertIsNotNone(first_epoch)
            selected_first = first_epoch or ""
            first_relative = current_junit_path(producer, 1)
            first_report_path = repo / first_relative
            first_report_path.parent.mkdir(parents=True)
            first_report_path.write_bytes(JUNIT)
            receipt_path = repo / "tmp/quality/runtime-script-results" / f"{producer}.json"
            receipt = result.make_receipt(
                producer,
                identity,
                selected_first,
                [(first_relative, JUNIT)],
                0,
            )
            result.commit_receipt(
                repo, producer, identity, selected_first, receipt_path, receipt
            )
            self.assertIsNotNone(result_verify.verify_receipt(
                repo, producer, identity, selected_first, receipt_path
            ))
            second_epoch = result.begin_fresh_run(repo, producer, identity)
            self.assertIsNotNone(second_epoch)
            self.assertNotEqual(first_epoch, second_epoch)
            with self.assertRaises(result.RuntimeScriptResultError):
                result_verify.verify_receipt(repo, producer, identity, selected_first, receipt_path)

    def test_report_plan_rejects_stale_missing_and_failed_rerun_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            subprocess.run(["git", "init", "--quiet"], cwd=repo, check=True)
            producer = IDENTITY_PARTS[0]
            first = junit_outputs.plan_reports(repo, producer, EPOCH, 1)
            output = repo / first.paths[0]
            output.write_bytes(JUNIT)
            self.assertEqual(junit_outputs.collect_reports(repo, first, 0), [(first.paths[0], JUNIT)])

            with self.assertRaises(junit.RuntimeScriptJUnitError):
                junit_outputs.plan_reports(repo, producer, EPOCH, 1)
            with self.assertRaises(junit.RuntimeScriptJUnitError):
                junit_outputs.collect_reports(repo, first, 1)

            next_epoch = "f" * 64
            second = junit_outputs.plan_reports(repo, producer, next_epoch, 1)
            with self.assertRaises(junit.RuntimeScriptJUnitError):
                junit_outputs.collect_reports(repo, second, 0)

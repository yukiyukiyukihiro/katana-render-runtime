from __future__ import annotations
import check_receipt
import json
from contextlib import redirect_stderr, redirect_stdout
import io
import subprocess
from unittest import mock
import full_check_admission as admission
from local_review_state import ReviewError
from admission_cases_support import DIGEST, HEAD
from admission_cases_fixture import AdmissionFixtureBase


class AdmissionReceiptTest(AdmissionFixtureBase):
    def test_receipt_binds_existing_harness_result_to_current_source(self) -> None:
        self.record()
        flags = self.verify()
        self.assertTrue(admission.receipt_accepted(flags))
        payload = json.loads(self.receipt.read_text(encoding="utf-8"))
        self.assertEqual(payload["pipeline"]["command"], list(admission.PREFLIGHT_COMMAND))
        self.assertEqual(payload["actual_head_sha"], HEAD)

    def test_changed_input_or_failed_harness_cannot_admit_full_check(self) -> None:
        self.record()
        self.assertFalse(admission.receipt_accepted(self.verify("c" * 64)))
        self.record(returncode=7)
        self.assertFalse(admission.receipt_accepted(self.verify()))

    def test_missing_invalid_or_old_head_receipt_cannot_admit_full_check(self) -> None:
        self.assertFalse(admission.receipt_accepted(self.verify()))
        self.receipt.parent.mkdir(parents=True)
        self.receipt.write_text("not-json", encoding="utf-8")
        self.assertFalse(admission.receipt_accepted(self.verify()))
        self.record()
        payload = json.loads(self.receipt.read_text(encoding="utf-8"))
        payload["actual_head_sha"] = "c" * 40
        self.receipt.write_text(json.dumps(payload), encoding="utf-8")
        self.assertFalse(admission.receipt_accepted(self.verify()))

    def test_changed_process_snapshot_or_dirty_worktree_cannot_admit_full_check(self) -> None:
        with mock.patch.object(
            check_receipt,
            "preflight_snapshot",
            return_value={"actual_head_sha": HEAD, "input_digest": "c" * 64, "worktree_clean": True},
        ):
            with self.assertRaisesRegex(ReviewError, "実行中に変化"):
                admission.record_preflight(
                    self.root,
                    before={"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True},
                    after={"actual_head_sha": HEAD, "input_digest": "c" * 64, "worktree_clean": True},
                    stdout="static contract",
                    returncode=0,
                    requires_clean=True,
                )
        self.record()
        with (
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            mock.patch.object(check_receipt, "input_digest", return_value=DIGEST),
            mock.patch.object(check_receipt, "git_head", return_value=HEAD),
            mock.patch.object(check_receipt, "worktree_clean", return_value=False),
        ):
            self.assertFalse(admission.receipt_accepted(admission.verify_receipt(self.root)))

    def test_dirty_local_receipt_is_bound_without_becoming_ci_admission(self) -> None:
        dirty = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": False}
        with (
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=dirty),
        ):
            admission.record_preflight(
                self.root,
                before=dirty,
                after=dirty,
                stdout="static contract",
                returncode=0,
                requires_clean=False,
            )
            flags = admission.verify_receipt(self.root, dirty)
        self.assertTrue(admission.receipt_accepted(flags))
        self.assertFalse(admission.ci_receipt_accepted(flags))

    def test_failed_preflight_preserves_its_exit_code(self) -> None:
        before = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        result = subprocess.CompletedProcess(admission.PREFLIGHT_COMMAND, 37, stdout="", stderr="")
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=before),
            mock.patch.object(subprocess, "run", return_value=result),
            mock.patch.object(check_receipt, "record_preflight") as record,
            mock.patch.object(check_receipt, "verify_receipt") as verify,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(admission.run_preflight(self.root, requires_clean=True).returncode, 37)
        record.assert_called_once_with(
            self.root,
            before=before,
            after=before,
            stdout="",
            returncode=37,
            requires_clean=True,
        )
        verify.assert_not_called()

    def test_failed_preflight_preserves_its_exit_code_when_source_changed(self) -> None:
        before = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        after = {"actual_head_sha": HEAD, "input_digest": "c" * 64, "worktree_clean": True}
        result = subprocess.CompletedProcess(admission.PREFLIGHT_COMMAND, 37, stdout="", stderr="")
        stderr = io.StringIO()
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", side_effect=[before, after]),
            mock.patch.object(subprocess, "run", return_value=result),
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            redirect_stdout(io.StringIO()),
            redirect_stderr(stderr),
        ):
            self.assertEqual(admission.run_preflight(self.root, requires_clean=True).returncode, 37)
        self.assertIn("証跡を拒否", stderr.getvalue())
        self.assertIn("exit=37", stderr.getvalue())
        self.assertFalse(self.receipt.exists())

from __future__ import annotations
import check_ci_receipt
import check_receipt
import json
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import subprocess
from unittest import mock
import full_check_admission as admission
from local_review_state import ReviewError
from admission_cases_support import DIGEST, HEAD, accepted_receipt_flags
from admission_cases_fixture import AdmissionFixtureBase


class AdmissionCiPreflightTest(AdmissionFixtureBase):
    def test_ci_preflight_runs_one_harness_and_records_before_after_snapshot(self) -> None:
        before = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        accepted = accepted_receipt_flags()
        result = subprocess.CompletedProcess(admission.PREFLIGHT_COMMAND, 0, stdout="contract", stderr="")
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=before),
            mock.patch.object(subprocess, "run", return_value=result) as run,
            mock.patch.object(check_receipt, "record_preflight") as record,
            mock.patch.object(check_receipt, "verify_receipt", return_value=accepted),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(admission.run_preflight(self.root, requires_clean=True).returncode, 0)
        run.assert_called_once_with(
            admission.PREFLIGHT_COMMAND,
            check=False,
            shell=False,
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        record.assert_called_once_with(
            self.root,
            before=before,
            after=before,
            stdout="contract",
            returncode=0,
            requires_clean=True,
        )

    def test_ci_preflight_rejects_missing_receipt_flag_before_reuse(self) -> None:
        before = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        result = subprocess.CompletedProcess(admission.PREFLIGHT_COMMAND, 0, stdout="", stderr="")
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=before),
            mock.patch.object(subprocess, "run", return_value=result),
            mock.patch.object(check_receipt, "record_preflight") as record,
            mock.patch.object(check_receipt, "verify_receipt", return_value={"receipt_present": False}),
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaisesRegex(ReviewError, "証跡"):
                admission.run_preflight(self.root, requires_clean=True)
        record.assert_called_once_with(
            self.root,
            before=before,
            after=before,
            stdout="",
            returncode=0,
            requires_clean=True,
        )

    def test_ci_cli_runs_preflight_before_source_static_and_requires_both_for_admission(self) -> None:
        current = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        preflight = subprocess.CompletedProcess(admission.PREFLIGHT_COMMAND, 0, stdout="ok", stderr="")
        static: subprocess.CompletedProcess[bytes] = subprocess.CompletedProcess(
            admission.SOURCE_STATIC_COMMAND, 0,
        )
        with (
            mock.patch.object(Path, "cwd", return_value=self.root),
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=current),
            mock.patch.object(subprocess, "run", side_effect=[preflight, static]) as run,
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(admission.main(["--run-preflight"]), 0)
            self.assertEqual(admission.main(["--verify-ci-admission"]), 1)
            self.assertEqual(admission.main(["--run-source-static"]), 0)
            self.assertEqual(admission.main(["--verify-ci-admission"]), 0)
        self.assertEqual([call.args[0] for call in run.call_args_list], [
            admission.PREFLIGHT_COMMAND, admission.SOURCE_STATIC_COMMAND,
        ])

    def test_ci_source_static_runs_once_and_records_same_source_result(self) -> None:
        before = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        result: subprocess.CompletedProcess[bytes] = subprocess.CompletedProcess(
            admission.SOURCE_STATIC_COMMAND, 0
        )
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=before),
            mock.patch.object(subprocess, "run", return_value=result) as run,
            mock.patch.object(check_ci_receipt, "record_source_static") as record,
            mock.patch.object(check_receipt, "verify_receipt", return_value=accepted_receipt_flags()),
            mock.patch.object(check_ci_receipt, "verify_ci_receipt", return_value={
                **accepted_receipt_flags(), "source_static_present": True,
                "source_static_passed": True, "source_static_source_matches": True,
            }),
        ):
            self.assertEqual(admission.run_source_static(self.root).returncode, 0)
        run.assert_called_once_with(admission.SOURCE_STATIC_COMMAND, check=False, shell=False, cwd=self.root)
        record.assert_called_once_with(self.root, before=before, after=before, returncode=0)

    def test_failed_source_static_preserves_its_exit_code_when_source_changed(self) -> None:
        before = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        after = {"actual_head_sha": HEAD, "input_digest": "c" * 64, "worktree_clean": True}
        result: subprocess.CompletedProcess[bytes] = subprocess.CompletedProcess(
            admission.SOURCE_STATIC_COMMAND, 43
        )
        stderr = io.StringIO()
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", side_effect=[before, after]),
            mock.patch.object(check_receipt, "verify_receipt", return_value=accepted_receipt_flags()),
            mock.patch.object(subprocess, "run", return_value=result),
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            redirect_stderr(stderr),
        ):
            self.assertEqual(admission.run_source_static(self.root).returncode, 43)
        self.assertIn("証跡を拒否", stderr.getvalue())
        self.assertIn("exit=43", stderr.getvalue())
        self.assertFalse(self.receipt.exists())

    def test_ci_source_static_requires_current_harness_receipt_before_running(self) -> None:
        with (
            mock.patch.object(check_receipt, "preflight_snapshot", return_value={
                "actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True,
            }),
            mock.patch.object(check_receipt, "verify_receipt", return_value={"receipt_present": False}),
            mock.patch.object(subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(ReviewError, "harness証跡"):
                admission.run_source_static(self.root)
        run.assert_not_called()

    def test_ci_source_static_rejects_a_local_only_preflight_receipt(self) -> None:
        current = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        self.record()
        payload = json.loads(self.receipt.read_text(encoding="utf-8"))
        payload["requires_clean"] = False
        self.receipt.write_text(json.dumps(payload), encoding="utf-8")
        with (
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            mock.patch.object(check_receipt, "preflight_snapshot", return_value=current),
            mock.patch.object(subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(ReviewError, "harness証跡"):
                admission.run_source_static(self.root)
        run.assert_not_called()

    def test_ci_receipt_rejects_missing_source_static_step(self) -> None:
        current = {"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True}
        with mock.patch.object(check_receipt, "verify_receipt", return_value=accepted_receipt_flags()):
            flags = admission.verify_ci_receipt(self.root, current)
        self.assertFalse(admission.ci_receipt_accepted(flags))

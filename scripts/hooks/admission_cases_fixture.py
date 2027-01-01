from __future__ import annotations
import check_receipt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
import full_check_admission as admission
from admission_cases_support import DIGEST, HEAD


class AdmissionFixtureBase(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.receipt = self.root / "tmp" / "full-check-admission" / "receipt.json"

    def record(self, returncode: int = 0) -> None:
        with (
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            mock.patch.object(
                check_receipt,
                "preflight_snapshot",
                return_value={"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True},
            ),
        ):
            admission.record_preflight(
                self.root,
                before={"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True},
                after={"actual_head_sha": HEAD, "input_digest": DIGEST, "worktree_clean": True},
                stdout="static contract",
                returncode=returncode,
                requires_clean=True,
            )

    def verify(self, digest: str = DIGEST) -> dict[str, object]:
        with (
            mock.patch.object(check_receipt, "receipt_path", return_value=self.receipt),
            mock.patch.object(check_receipt, "input_digest", return_value=digest),
            mock.patch.object(check_receipt, "git_head", return_value=HEAD),
            mock.patch.object(check_receipt, "worktree_clean", return_value=True),
        ):
            return dict(admission.verify_receipt(self.root))

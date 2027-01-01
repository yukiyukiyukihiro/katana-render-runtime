from __future__ import annotations
from typing import cast
from local_review_state import ReviewError
from self_review_cases_support import HEAD
from self_review_cases_fixture import SelfReviewFixtureBase


class SelfReviewAdmissionTest(SelfReviewFixtureBase):
    def test_reviewed_release_can_run_while_later_checks_are_pending(self) -> None:
        self.verify()
        self.assertEqual(self.git.call_count, 3)

    def test_full_quality_gate_requires_evidence_for_local_prerequisites(self) -> None:
        tasks = cast(list[object], self.document["tasks"])
        prerequisite: dict[str, object] = {
            "id": "workflow-reuse",
            "blocks_full_quality_gate": True,
            "evidence": "",
        }
        tasks.append(prerequisite)
        self.git.side_effect = None
        self.git.return_value = "release/v0.4.24\n"
        for state in ("pending", "running", "failed", "done"):
            with self.subTest(state=state):
                prerequisite["state"] = state
                self.write_ledger()
                with self.assertRaisesRegex(ReviewError, "ローカル作業が残っています.*workflow-reuse"):
                    self.verify()
        prerequisite["evidence"] = "verified reuse result"
        self.write_ledger()
        self.git.side_effect = ["release/v0.4.24\n", HEAD + "\n", ""]
        self.verify()

    def test_rejects_an_invalid_local_prerequisite_flag(self) -> None:
        tasks = cast(list[object], self.document["tasks"])
        tasks.append({"id": "workflow-reuse", "blocks_full_quality_gate": "true"})
        self.write_ledger()
        with self.assertRaisesRegex(ReviewError, "先行タスク指定が不正です"):
            self.verify()

    def test_no_codex_thread_does_not_add_requirements(self) -> None:
        self.verify("")
        self.git.assert_not_called()

    def test_non_release_branch_keeps_existing_quality_workflow(self) -> None:
        self.git.side_effect = ["fix/example\n"]
        self.verify()
        self.assertEqual(self.git.call_count, 1)

    def test_rejects_unfinished_review_and_declared_repairs(self) -> None:
        for update, message in (
            ({"state": "running"}, "自己レビューが完了していません"),
            ({"pending_fixes": ["handle a review finding"]}, "修正作業が残っています"),
            ({"pending_fixes": None}, "修正作業が残っています"),
        ):
            with self.subTest(update=update):
                original = self.review.copy()
                self.review.update(update)
                self.write_ledger()
                self.git.side_effect = ["release/v0.4.24\n"]
                with self.assertRaisesRegex(ReviewError, message):
                    self.verify()
                self.review.clear()
                self.review.update(original)

    def test_rejects_review_of_old_head_or_dirty_checkout(self) -> None:
        for actual_head, status, message in (
            ("b" * 40, "", "レビュー対象と一致しません"),
            (HEAD, " M src/lib.rs\n", "未コミットの変更があります"),
        ):
            with self.subTest(actual_head=actual_head, status=status):
                self.git.side_effect = ["release/v0.4.24\n", actual_head + "\n", status]
                with self.assertRaisesRegex(ReviewError, message):
                    self.verify()

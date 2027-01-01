from __future__ import annotations
from typing import cast
from local_review_state import ReviewError
from self_review_cases_support import HEAD
from self_review_cases_fixture import SelfReviewFixtureBase


class SelfReviewReproductionTest(SelfReviewFixtureBase):
    def test_heavy_failure_requires_current_clean_minimum_reproduction(self) -> None:
        self.add_minimum_reproduction()
        self.verify()

        cases: tuple[tuple[dict[str, object], str], ...] = (
            ({"exit_code": 1}, "現在のclean HEAD"),
            ({"exit_code": False}, "現在のclean HEAD"),
            ({"command": []}, "現在のclean HEAD"),
            ({"cwd": str(self.home)}, "現在のclean HEAD"),
            ({"input_digest": "c" * 64}, "現在のclean HEAD"),
            ({"head_at_start": "d" * 40}, "現在のclean HEAD"),
            ({"head_at_end": "e" * 40}, "現在のclean HEAD"),
            ({"dirty_at_start": True}, "現在のclean HEAD"),
        )
        for update, message in cases:
            with self.subTest(update=update):
                self.add_minimum_reproduction(record_update=update)
                self.git.side_effect = ["release/v0.4.24\n", HEAD + "\n", ""]
                with self.assertRaisesRegex(ReviewError, message):
                    self.verify()

    def test_heavy_failure_rejects_invalid_or_changed_evidence(self) -> None:
        self.add_minimum_reproduction()
        failure = cast(dict[str, object], self.review["heavy_failure"])
        reproduction = cast(dict[str, str], failure["minimum_reproduction"])
        log = self.root / reproduction["log"]
        log.write_text("changed\n", encoding="utf-8")
        with self.assertRaisesRegex(ReviewError, "ログhashが一致しません"):
            self.verify()

        self.review["heavy_failure"] = {"input_digest": "b" * 64}
        self.write_ledger()
        self.git.side_effect = ["release/v0.4.24\n", HEAD + "\n", ""]
        with self.assertRaisesRegex(ReviewError, "重い失敗の記録が不正です"):
            self.verify()

    def test_heavy_failure_rejects_linked_evidence_with_unchanged_content(self) -> None:
        self.add_minimum_reproduction()
        failure = cast(dict[str, object], self.review["heavy_failure"])
        reproduction = cast(dict[str, str], failure["minimum_reproduction"])
        log = self.root / reproduction["log"]
        original = log.rename(log.with_suffix(".original"))
        log.symlink_to(original)
        with self.assertRaisesRegex(ReviewError, "通常ファイルではありません"):
            self.verify()

    def test_rejects_missing_or_ambiguous_release_review(self) -> None:
        for tasks in ([], [self.review, self.review]):
            with self.subTest(tasks=tasks):
                self.document["tasks"] = tasks
                self.write_ledger()
                self.git.side_effect = ["release/v0.4.24\n"]
                with self.assertRaisesRegex(ReviewError, "自己レビュー項目が一意ではありません"):
                    self.verify()

    def test_rejects_unbound_ledger_and_invalid_thread_id(self) -> None:
        self.document["cwd"] = str(self.home / "another")
        self.write_ledger()
        with self.assertRaisesRegex(ReviewError, "台帳の作業場所またはセッションが一致しません"):
            self.verify()
        self.git.side_effect = ["release/v0.4.24\n"]
        with self.assertRaisesRegex(ReviewError, "CodexセッションIDが不正です"):
            self.verify("../another")

    def test_rejects_missing_ledger(self) -> None:
        self.ledger.unlink()
        with self.assertRaisesRegex(ReviewError, "作業台帳を読み込めません"):
            self.verify()

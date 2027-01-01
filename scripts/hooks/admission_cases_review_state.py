from __future__ import annotations
import check_receipt
import check_review_pages
import json
import os
from contextlib import redirect_stdout
import io
from unittest import mock
import full_check_admission as admission
from local_review_state import ReviewError
from admission_cases_support import HEAD, accepted_receipt_flags
from admission_cases_fixture import AdmissionFixtureBase


class AdmissionReviewStateTest(AdmissionFixtureBase):
    def test_formal_changes_requested_uses_latest_decision_across_pr_history(self) -> None:
        reviews = [
            {"id": 1, "submitted_at": "2026-01-01T00:00:00Z", "commit_id": HEAD, "state": "CHANGES_REQUESTED", "user": {"login": "reviewer"}},
            {"id": 2, "submitted_at": "2026-01-02T00:00:00Z", "commit_id": HEAD, "state": "APPROVED", "user": {"login": "reviewer"}},
            {"id": 3, "submitted_at": "2026-01-03T00:00:00Z", "commit_id": HEAD, "state": "CHANGES_REQUESTED", "user": {"login": "other"}},
            {"id": 4, "submitted_at": "2026-01-04T00:00:00Z", "commit_id": "c" * 40, "state": "CHANGES_REQUESTED", "user": {"login": "old-head"}},
            {"id": 5, "submitted_at": "2026-01-05T00:00:00Z", "commit_id": HEAD, "state": "COMMENTED", "user": {"login": "old-head"}},
            {"id": 6, "submitted_at": "2026-01-06T00:00:00Z", "commit_id": "d" * 40, "state": "CHANGES_REQUESTED", "user": {"login": "dismissed"}},
            {"id": 7, "submitted_at": "2026-01-07T00:00:00Z", "commit_id": HEAD, "state": "DISMISSED", "user": {"login": "dismissed"}},
        ]
        self.assertEqual(admission.formal_changes_requested(reviews), 2)

    def test_undismissed_changes_requested_on_old_commit_blocks_ready_pr(self) -> None:
        reviews = [
            {"id": 1, "submitted_at": "2026-01-01T00:00:00Z", "commit_id": "c" * 40, "state": "CHANGES_REQUESTED", "user": {"login": "reviewer"}},
        ]
        self.assertEqual(admission.formal_changes_requested(reviews), 1)

    def test_ready_pr_review_collects_formal_changes_requested(self) -> None:
        event = self.root / "event.json"
        event.write_text(json.dumps({"number": 23, "pull_request": {"draft": False, "head": {"sha": HEAD}}}), encoding="utf-8")
        completed = '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '","has_unresolved_findings":false,"status":"completed"}} -->'
        comments = [{"user": {"login": admission.TRUSTED_BOT, "type": "Bot"}, "body": completed}]
        reviews = [{"id": 1, "submitted_at": "2026-01-01T00:00:00Z", "commit_id": HEAD, "state": "CHANGES_REQUESTED", "user": {"login": "reviewer"}}]
        threads: dict[str, object] = {
            "data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}
        }
        with (
            mock.patch.object(check_receipt, "git_head", return_value=HEAD),
            mock.patch.object(check_review_pages, "_gh_json", side_effect=[comments, reviews, [threads]]),
        ):
            flags = admission.verify_ready_pr_review(self.root, event, "owner/repository")
        self.assertEqual(flags["formal_changes_requested"], 1)

    def test_ready_pr_cli_rejects_formal_changes_requested(self) -> None:
        flags = {"review_complete": True, "unresolved_threads": 0, "formal_changes_requested": 1}
        with (
            mock.patch.dict(os.environ, {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": "event.json", "GITHUB_REPOSITORY": "owner/repository"}, clear=True),
            mock.patch.object(admission, "verify_ready_pr_review", return_value=flags),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(admission.main(["--verify-ready-pr-review"]), 1)

    def test_local_receipt_cli_never_queries_pr_review_state(self) -> None:
        accepted = accepted_receipt_flags()
        with (
            mock.patch.object(check_receipt, "verify_receipt", return_value=accepted),
            mock.patch.object(check_review_pages, "_gh_json") as gh,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(admission.main([]), 0)
        gh.assert_not_called()

    def test_malformed_ready_pr_event_fails_closed(self) -> None:
        event = self.root / "event.json"
        event.write_text("{}", encoding="utf-8")
        with self.assertRaises(ReviewError):
            admission.verify_ready_pr_review(self.root, event, "owner/repository")

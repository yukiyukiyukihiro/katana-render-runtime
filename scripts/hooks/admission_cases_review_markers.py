from __future__ import annotations
import check_receipt
import check_review_pages
import json
import hashlib
from unittest import mock
import full_check_admission as admission
from local_review_state import ReviewError
from admission_cases_support import HEAD
from admission_cases_fixture import AdmissionFixtureBase


class AdmissionReviewMarkersTest(AdmissionFixtureBase):
    def test_review_marker_requires_current_head_and_completed_status(self) -> None:
        body = '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '","has_unresolved_findings":false,"status":"completed"}} -->'
        self.assertTrue(admission.review_receipt_matches(body, HEAD))
        self.assertFalse(admission.review_receipt_matches(body, "c" * 40))
        self.assertFalse(admission.review_receipt_matches(body.replace("false", "true"), HEAD))

    def test_ready_pr_review_reports_unresolved_threads(self) -> None:
        event = self.root / "event.json"
        event.write_text(json.dumps({"number": 23, "pull_request": {"draft": False, "head": {"sha": HEAD}}}), encoding="utf-8")
        comments = [{"user": {"login": admission.TRUSTED_BOT, "type": "Bot"}, "body": '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '","has_unresolved_findings":false,"status":"completed"}} -->'}]
        threads = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [{"isResolved": False}], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}}
        with (
            mock.patch.object(check_receipt, "git_head", return_value=HEAD),
            mock.patch.object(check_review_pages, "_gh_json", side_effect=[comments, [], [threads]]),
        ):
            flags = admission.verify_ready_pr_review(self.root, event, "owner/repository")
        self.assertTrue(flags["review_complete"])
        self.assertEqual(flags["unresolved_threads"], 1)

    def test_newer_review_for_same_head_replaces_an_older_completion(self) -> None:
        event = self.root / "event.json"
        event.write_text(json.dumps({"number": 23, "pull_request": {"draft": False, "head": {"sha": HEAD}}}), encoding="utf-8")
        old = '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '","has_unresolved_findings":false,"status":"completed"}} -->'
        newer = '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '","status":"failed"}} -->'
        comments = [
            {"id": 1, "updated_at": "2026-01-01T00:00:00Z", "user": {"login": admission.TRUSTED_BOT, "type": "Bot"}, "body": old},
            {"id": 2, "updated_at": "2026-01-02T00:00:00Z", "user": {"login": admission.TRUSTED_BOT, "type": "Bot"}, "body": newer},
        ]
        threads: dict[str, object] = {
            "data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}
        }
        with (
            mock.patch.object(check_receipt, "git_head", return_value=HEAD),
            mock.patch.object(check_review_pages, "_gh_json", side_effect=[comments, [], [threads]]),
        ):
            flags = admission.verify_ready_pr_review(self.root, event, "owner/repository")
        self.assertFalse(flags["review_complete"])

    def test_stale_findings_require_current_formal_review_and_complete_resolved_graph(self) -> None:
        event = self.root / "event.json"
        pull = {"draft": False, "head": {"sha": HEAD}, "body": "body", "user": {"login": "owner"}}
        event.write_text(json.dumps({"number": 23, "pull_request": pull}), encoding="utf-8")
        body = '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '","has_unresolved_findings":true,"status":"completed"}} -->'
        marker = f'<!-- krr-review phase=final head={HEAD} body-sha256={hashlib.sha256(b"body").hexdigest()} -->'
        comments = [
            {"user": {"login": admission.TRUSTED_BOT, "type": "Bot"}, "body": body},
            {"user": {"login": "owner", "type": "User"}, "body": marker, "created_at": "2026-01-01T00:00:00Z"},
        ]
        formal = {"commit_id": HEAD, "state": "COMMENTED", "user": {
            "login": admission.TRUSTED_BOT, "type": "Bot",
            "id": admission.TRUSTED_BOT_ID, "node_id": admission.TRUSTED_BOT_NODE_ID,
        },
                  "body": f"<!-- codex-review-receipt:v1 -->\n**Reviewed commit:** `{HEAD[:10]}`", "submitted_at": "2026-01-01T00:01:00Z"}
        def graph(resolved: bool, next_page: bool = False) -> dict[str, object]:
            return {"data": {"repository": {"pullRequest": {"reviewThreads": {
                "nodes": [{"isResolved": resolved}],
                "pageInfo": {"hasNextPage": next_page, "endCursor": "cursor"},
            }}}}}
        cases = [
            ([formal], [graph(True)], True),
            ([formal], [graph(False)], False),
            ([], [graph(True)], False),
            ([{**formal, "commit_id": "c" * 40}], [graph(True)], False),
            ([{**formal, "body": "unrelated"}], [graph(True)], False),
            ([{**formal, "submitted_at": "2025-01-01T00:00:00Z"}], [graph(True)], False),
            ([{**formal, "user": {"login": "other", "type": "Bot"}}], [graph(True)], False),
        ]
        for reviews, threads, expected in cases:
            with self.subTest(reviews=reviews, threads=threads), mock.patch.object(
                check_review_pages, "_gh_json", side_effect=[comments, reviews, threads]
            ):
                flags = admission.verify_ready_pr_review(self.root, event, "owner/repository")
                self.assertEqual(flags["review_complete"], expected)
        with mock.patch.object(check_review_pages, "_gh_json", side_effect=[comments, [formal], [graph(True, True)]]):
            with self.assertRaisesRegex(ReviewError, "pagination"):
                admission.verify_ready_pr_review(self.root, event, "owner/repository")
        comments[0]["body"] = body.replace('"status":"completed"', '"status":"running"')
        with mock.patch.object(check_review_pages, "_gh_json", side_effect=[comments, [formal], [graph(True)]]):
            self.assertTrue(admission.verify_ready_pr_review(self.root, event, "owner/repository")["review_complete"])

    def test_trusted_issue_receipt_requires_current_head_marker_and_clear_no_issue_body(self) -> None:
        event = self.root / "event.json"
        pull = {"draft": False, "head": {"sha": HEAD}, "body": "body", "user": {"login": "owner", "type": "User"}}
        event.write_text(json.dumps({"number": 23, "pull_request": pull}), encoding="utf-8")
        digest = hashlib.sha256(b"body").hexdigest()
        marker = f"<!-- krr-review phase=final head={HEAD} body-sha256={digest} -->"
        receipt = f"<!-- codex-review-receipt:v1 -->\n\nCodex Review: Didn't find any major issues. Delightful!\n\n**Reviewed commit:** `{HEAD[:10]}`"
        marker_comment = {"user": {"login": "owner", "type": "User"}, "body": marker, "created_at": "2026-01-01T00:00:00Z"}
        bot_user: dict[str, object] = {"login": admission.TRUSTED_BOT, "type": "Bot", "id": admission.TRUSTED_BOT_ID, "node_id": admission.TRUSTED_BOT_NODE_ID}
        trusted: dict[str, object] = {"user": bot_user, "body": receipt, "created_at": "2026-01-01T00:01:00Z", "updated_at": "2026-01-01T00:01:00Z"}
        threads = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}}
        cases = [
            (trusted, True),
            ({**trusted, "body": receipt.replace("Delightful!", "Already looking forward to the next diff.")}, True),
            ({**trusted, "body": receipt.replace("Delightful!", "What shall we delve into next?")}, True),
            ({**trusted, "body": receipt.replace("Delightful!", "Breezy!")}, True),
            ({**trusted, "body": "Quoted receipt:\n" + receipt}, False),
            ({**trusted, "body": receipt.replace(" Delightful!", "\n\nDelightful!")}, False),
            ({**trusted, "created_at": "2025-12-31T23:59:00Z"}, False),
            ({**trusted, "user": {**bot_user, "login": "other[bot]"}}, False),
            ({**trusted, "user": {**bot_user, "id": 1}}, False),
            ({**trusted, "user": {**bot_user, "node_id": "other"}}, False),
            ({**trusted, "body": receipt.replace(HEAD[:10], "c" * 10)}, False),
            ({**trusted, "updated_at": "2025-12-31T23:59:00Z"}, False),
            ({**trusted, "body": receipt.replace("Didn't find any major issues.", "Issues found.")}, False),
            ({**trusted, "body": receipt.replace("**Reviewed commit:**", "**Reviewed commit:**\n**Reviewed commit:**")}, False),
        ]
        for item, expected in cases:
            with self.subTest(item=item), mock.patch.object(
                check_review_pages, "_gh_json", side_effect=[[marker_comment, item], [], [threads]]
            ):
                flags = admission.verify_ready_pr_review(self.root, event, "owner/repository")
                self.assertEqual(flags["review_complete"], expected)
        with mock.patch.object(check_review_pages, "_gh_json", side_effect=[[marker_comment, trusted, trusted], [], [threads]]):
            self.assertTrue(admission.verify_ready_pr_review(self.root, event, "owner/repository")["review_complete"])
        stale_marker = {
            "user": {"login": "owner", "type": "User"},
            "body": "<!-- krr-review phase=final head=" + "c" * 40 + " body-sha256=" + digest + " -->",
            "created_at": "2026-01-01T00:02:00Z",
        }
        with mock.patch.object(
            check_review_pages, "_gh_json", side_effect=[[marker_comment, stale_marker, trusted], [], [threads]]
        ):
            flags = admission.verify_ready_pr_review(self.root, event, "owner/repository")
            self.assertFalse(flags["review_complete"])
        unresolved = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [{"isResolved": False}], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}}
        request = {"id": 1, "state": "CHANGES_REQUESTED", "submitted_at": "2026-01-01T00:01:01Z", "user": {"login": "reviewer"}}
        for reviews, graph in (([], unresolved), ([request], threads)):
            with mock.patch.object(check_review_pages, "_gh_json", side_effect=[[marker_comment, trusted], reviews, [graph]]):
                self.assertFalse(admission.verify_ready_pr_review(self.root, event, "owner/repository")["review_complete"])

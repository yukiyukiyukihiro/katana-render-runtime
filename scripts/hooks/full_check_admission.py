#!/usr/bin/env python3
"""Bind the lightweight harness preflight to the source admitted to the Moon full check."""
from __future__ import annotations
import check_ci_receipt
import check_preflight
import check_receipt
import check_review_pages

import argparse
from collections.abc import Mapping
import json
import os
from pathlib import Path
import subprocess
import sys
from local_review_state import ReviewError, strict_json
from check_receipt import (
    PREFLIGHT_COMMAND as PREFLIGHT_COMMAND,
    SOURCE_STATIC_COMMAND as SOURCE_STATIC_COMMAND,
    TRUSTED_BOT as TRUSTED_BOT,
    TRUSTED_BOT_ID as TRUSTED_BOT_ID,
    TRUSTED_BOT_NODE_ID as TRUSTED_BOT_NODE_ID,
    git_head as git_head,
    input_digest as input_digest,
    preflight_snapshot as preflight_snapshot,
    receipt_accepted as receipt_accepted,
    receipt_path as receipt_path,
    record_preflight as record_preflight,
    verify_receipt as verify_receipt,
    worktree_clean as worktree_clean,
)
from check_preflight import run_preflight as run_preflight
from check_ci_receipt import (
    ci_receipt_accepted as ci_receipt_accepted,
    record_source_static as record_source_static,
    run_source_static as run_source_static,
    verify_ci_receipt as verify_ci_receipt,
)
from check_review_pages import _complete_thread_pages, _flatten_pages, _unresolved_thread_count
from check_review_pages import _gh_json as _gh_json
from check_review_decisions import _trusted_formal_review_for_head, _trusted_issue_receipt_for_head
from check_review_decisions import formal_changes_requested as formal_changes_requested


def review_receipt_state(body: str) -> Mapping[str, object] | None:
    marker = "<!-- codex-review-state:v1 "
    start = body.find(marker)
    end = body.find(" -->", start)
    if start < 0 or end < 0:
        return None
    try:
        state = strict_json(body[start + len(marker):end]).get("code_review")
    except (AttributeError, ReviewError):
        return None
    return state if isinstance(state, dict) else None


def review_receipt_matches(body: str, head: str) -> bool:
    state = review_receipt_state(body)
    return bool(
        state
        and state.get("commit_sha") == head
        and state.get("status") == "completed"
        and state.get("has_unresolved_findings") is False
    )


def verify_ready_pr_review(root: Path, event_path: Path, repository: str) -> Mapping[str, object]:
    """Use immutable PR event identity; this is intentionally not used for Draft checks."""
    try:
        event = strict_json(event_path.read_text(encoding="utf-8"))
        pull = event["pull_request"]
        number = event["number"]
        head = pull["head"]["sha"]
    except (OSError, KeyError, TypeError, ReviewError) as error:
        raise ReviewError("pull request event identity is unavailable") from error
    if type(number) is not int or not isinstance(head, str) or not head or pull.get("draft") is not False:
        raise ReviewError("ready pull request identity is invalid")
    # pull_request jobs normally use GitHub's synthetic merge checkout.  Review
    # identity is therefore bound to the immutable event head, not GITHUB_SHA.
    owner, name = repository.split("/", 1)
    comments = _flatten_pages(check_review_pages._gh_json([
        "gh", "api", "--paginate", "--slurp", f"repos/{repository}/issues/{number}/comments?per_page=100",
    ]))
    formal_reviews = _flatten_pages(check_review_pages._gh_json([
        "gh", "api", "--paginate", "--slurp", f"repos/{repository}/pulls/{number}/reviews?per_page=100",
    ]))
    query = (
        "query($owner:String!,$repo:String!,$number:Int!,$endCursor:String){repository(owner:$owner,name:$repo){"
        "pullRequest(number:$number){reviewThreads(first:100,after:$endCursor){nodes{isResolved}pageInfo{hasNextPage,endCursor}}}}}"
    )
    threads = _flatten_pages(check_review_pages._gh_json([
        "gh", "api", "graphql", "--paginate", "--slurp", "-f", f"query={query}",
        "-F", f"owner={owner}", "-F", f"repo={name}", "-F", f"number={number}", "-F", "endCursor=null",
    ]))
    matching = [
        item for item in comments
        if isinstance(item, dict)
        and isinstance(item.get("user"), dict)
        and item["user"].get("login") == TRUSTED_BOT
        and item["user"].get("type") == "Bot"
        and isinstance(item.get("body"), str)
        and (review_receipt_state(item["body"]) or {}).get("commit_sha") == head
    ]
    latest = max(
        matching,
        key=lambda item: (str(item.get("updated_at", "")), str(item.get("id", ""))),
        default=None,
    )
    review_complete = bool(latest and review_receipt_matches(str(latest["body"]), head))
    if not _complete_thread_pages(threads):
        raise ReviewError("GitHub review thread pagination is incomplete")
    unresolved = _unresolved_thread_count(threads)
    changes_requested = formal_changes_requested(formal_reviews)
    if not review_complete and unresolved == 0 and changes_requested == 0:
        review_complete = (
            _trusted_formal_review_for_head(formal_reviews, comments, pull, head)
            or _trusted_issue_receipt_for_head(comments, pull, head)
        )
    return {
        "review_complete": review_complete,
        "unresolved_threads": unresolved,
        "formal_changes_requested": changes_requested,
        "review_head_sha": head,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-ready-pr-review", action="store_true")
    parser.add_argument("--run-preflight", action="store_true")
    parser.add_argument("--run-source-static", action="store_true")
    parser.add_argument("--verify-ci-admission", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    try:
        if args.run_preflight:
            return check_preflight.run_preflight(root, requires_clean=True).returncode
        if args.run_source_static:
            return run_source_static(root).returncode
        if args.verify_ci_admission:
            flags = check_ci_receipt.verify_ci_receipt(root)
            print(json.dumps(flags, sort_keys=True))
            return 0 if ci_receipt_accepted(flags) else 1
        if args.verify_ready_pr_review:
            if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
                return 0
            event_path = os.environ.get("GITHUB_EVENT_PATH")
            repository = os.environ.get("GITHUB_REPOSITORY")
            if not event_path or not repository:
                raise ReviewError("ready PR review context is unavailable")
            flags = verify_ready_pr_review(root, Path(event_path), repository)
            print(json.dumps(flags, sort_keys=True))
            return 0 if (
                flags["review_complete"] is True
                and flags["unresolved_threads"] == 0
                and flags["formal_changes_requested"] == 0
            ) else 1
        flags = check_receipt.verify_receipt(root)
        print(json.dumps(flags, sort_keys=True))
        return 0 if receipt_accepted(flags) else 1
    except (OSError, subprocess.SubprocessError, ReviewError, ValueError) as error:
        print(f"full-check admission rejected: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

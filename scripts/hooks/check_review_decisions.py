from __future__ import annotations

from collections.abc import Iterable, Mapping
import hashlib
import re
from datetime import datetime
from local_review_state import ReviewError
from check_receipt import TRUSTED_BOT, TRUSTED_BOT_ID, TRUSTED_BOT_NODE_ID


def _trusted_formal_review_for_head(
    reviews: list[object], comments: list[object], pull: Mapping[str, object], head: str,
) -> bool:
    final_time = _latest_final_marker_time(comments, pull, head)
    if final_time is None:
        return False
    for review in reviews:
        if not isinstance(review, dict) or not isinstance(review.get("user"), dict):
            continue
        author = review["user"]
        if (
            author.get("login") != TRUSTED_BOT or author.get("type") != "Bot"
            or author.get("id") != TRUSTED_BOT_ID or author.get("node_id") != TRUSTED_BOT_NODE_ID
            or review.get("commit_id") != head or review.get("state") != "COMMENTED"
        ):
            continue
        text = review.get("body")
        submitted = review.get("submitted_at")
        if not isinstance(text, str) or not isinstance(submitted, str):
            continue
        matches = re.findall(r"(?m)^\*\*Reviewed commit:\*\* `([0-9a-f]{7,40})`\s*$", text)
        if len(matches) != 1 or not head.startswith(matches[0]) or "<!-- codex-review-receipt:v1 -->" not in text:
            continue
        try:
            if datetime.fromisoformat(submitted.replace("Z", "+00:00")) > final_time:
                return True
        except (ValueError, TypeError):
            continue
    return False


def _latest_final_marker_time(
    comments: list[object], pull: Mapping[str, object], head: str,
) -> datetime | None:
    author = pull.get("user")
    body = pull.get("body")
    if not isinstance(author, dict) or not isinstance(author.get("login"), str) or not isinstance(body, str):
        return None
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    marker = f"<!-- krr-review phase=final head={head} body-sha256={digest} -->"
    markers: list[tuple[datetime, str]] = []
    for item in comments:
        if not isinstance(item, dict) or not isinstance(item.get("user"), dict):
            continue
        user = item["user"]
        text = item.get("body")
        if (
            user.get("login") != author["login"]
            or user.get("type") != "User"
            or not isinstance(text, str)
            or "<!-- krr-review phase=final " not in text
        ):
            continue
        try:
            created = datetime.fromisoformat(str(item.get("created_at")).replace("Z", "+00:00"))
        except (ValueError, TypeError):
            continue
        markers.append((created, text))
    if not markers:
        return None
    final_time, latest_marker = max(markers, key=lambda pair: pair[0])
    return final_time if marker in latest_marker else None


def _trusted_issue_receipt_for_head(
    comments: list[object], pull: Mapping[str, object], head: str,
) -> bool:
    marker_time = _latest_final_marker_time(comments, pull, head)
    if marker_time is None:
        return False
    receipt_header = re.compile(
        r"\A<!-- codex-review-receipt:v1 -->\n\n"
        r"Codex Review: Didn't find any major issues\.(?: [^<>\r\n]{1,160})?\n\n"
        r"\*\*Reviewed commit:\*\* `([0-9a-f]{10,40})`(?:\n|\Z)"
    )
    for item in comments:
        if not isinstance(item, dict) or not isinstance(item.get("user"), dict):
            continue
        user = item["user"]
        text = item.get("body")
        created = item.get("created_at")
        updated = item.get("updated_at")
        if (
            user.get("login") != TRUSTED_BOT
            or user.get("type") != "Bot"
            or user.get("id") != TRUSTED_BOT_ID
            or user.get("node_id") != TRUSTED_BOT_NODE_ID
            or not isinstance(text, str)
            or not isinstance(created, str)
            or not isinstance(updated, str)
        ):
            continue
        reviewed = receipt_header.match(text)
        if (reviewed is None or text.count("**Reviewed commit:**") != 1
                or text.count("<!-- codex-review-receipt:v1 -->") != 1
                or not head.startswith(reviewed.group(1))):
            continue
        try:
            created_time = datetime.fromisoformat(created.replace("Z", "+00:00"))
            updated_time = datetime.fromisoformat(updated.replace("Z", "+00:00"))
            if not marker_time < created_time <= updated_time:
                continue
        except (ValueError, TypeError):
            continue
        return True
    return False


def formal_changes_requested(reviews: Iterable[object]) -> int:
    """Count each reviewer's unresolved change request across the whole PR history."""
    latest: dict[str, tuple[tuple[str, str], str]] = {}
    for review in reviews:
        if not isinstance(review, dict):
            raise ReviewError("formal review response is invalid")
        user = review.get("user")
        state = review.get("state")
        if not isinstance(user, dict) or not isinstance(user.get("login"), str) or not isinstance(state, str):
            raise ReviewError("formal review response is invalid")
        # A pending review is not submitted, and a comment-only review does not
        # dismiss a prior change request.  Only a subsequent approval or an
        # explicit dismissal clears the reviewer's blocking state.
        if state not in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            continue
        login = user["login"]
        order = (str(review.get("submitted_at", "")), str(review.get("id", "")))
        if login not in latest or latest[login][0] < order:
            latest[login] = (order, state)
    return sum(state == "CHANGES_REQUESTED" for _order, state in latest.values())

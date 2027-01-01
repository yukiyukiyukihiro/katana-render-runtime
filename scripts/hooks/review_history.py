from __future__ import annotations
import review_command_io

from pathlib import Path
import re
from local_review_contract import MODEL, REASONING
from local_review_state import ReviewError, digest
from local_review_state import strict_json
from review_input_schema import input_issue_numbers, json_object


def branch_identity(root: Path) -> str | None:
    try:
        branch = review_command_io.command(["git", "symbolic-ref", "--quiet", "--short", "HEAD"], root).strip()
    except ReviewError:
        return None
    return branch or None


def retained_context_payload(root: Path, inputs: dict[str, object], reviewed_head_sha: str) -> dict[str, object]:
    context = {
        "schema": 1,
        "branch": branch_identity(root) or "",
        "input_sha256": digest(inputs),
        "reviewed_head_sha": reviewed_head_sha,
    }
    return {**context, "context_sha256": digest(context)}


def retained_context_matches(
    receipt: Path, stored: dict[str, object], root: Path | None, base: str | None = None
) -> bool:
    context_path = receipt.parent / "last-input-context.json"
    if root is None or not context_path.is_file():
        return False
    context: object = strict_json(context_path.read_text())
    current_branch = branch_identity(root)
    if not isinstance(context, dict) or set(context) != {
        "schema", "branch", "input_sha256", "reviewed_head_sha", "context_sha256"
    }:
        return False
    reviewed_head_sha = context.get("reviewed_head_sha")
    context_body = {key: context[key] for key in (
        "schema", "branch", "input_sha256", "reviewed_head_sha"
    )}
    if (
        context.get("schema") != 1
        or not isinstance(context.get("branch"), str)
        or not context["branch"]
        or context.get("input_sha256") != digest(stored)
        or current_branch != context["branch"]
        or not isinstance(reviewed_head_sha, str)
        or re.fullmatch(r"[0-9a-f]{40}", reviewed_head_sha) is None
        or context.get("context_sha256") != digest(context_body)
    ):
        return False
    try:
        review_command_io.command(["git", "merge-base", "--is-ancestor", reviewed_head_sha, "HEAD"], root)
    except ReviewError:
        return False
    if base is not None:
        try:
            review_command_io.command(["git", "rev-parse", "--verify", f"{base}^{{commit}}"], root)
        except ReviewError:
            return False
        try:
            base_merge_sha = review_command_io.command(["git", "merge-base", reviewed_head_sha, base], root).strip()
        except ReviewError:
            return False
        if re.fullmatch(r"[0-9a-f]{40}", base_merge_sha) is None:
            return False
        return base_merge_sha != reviewed_head_sha
    return True


def retained_inputs(
    receipt: Path, numbers: list[int] | None = None, *, root: Path | None = None,
    base: str | None = None,
) -> dict[str, object] | None:
    path = receipt.parent / "last-input.json"
    if not path.exists():
        return None
    stored_value: object = strict_json(path.read_text())
    if not isinstance(stored_value, dict):
        raise ReviewError("retained input has no Issue identity")
    stored = json_object(stored_value, "retained input")
    stored_numbers = input_issue_numbers(stored)
    if numbers is not None and sorted(stored_numbers) != sorted(numbers):
        return None
    report_path = receipt.parent / "last-review.json"
    if not report_path.is_file():
        # 初回失敗ではCodex起動前にlast-inputだけが残るため、診断原本として保持し、
        # レビュー結果とは扱わず、現在のIssue/requirements指定による再試行を妨げない。
        return None
    report: object = strict_json(report_path.read_text())
    if not isinstance(report, dict):
        raise ReviewError("retained review is not a structured object")
    if report.get("input_sha256") != digest(stored):
        # 診断原本は保持するが、別入力の結果を現在のレビュー文脈へ流用しない。
        return None
    if not retained_context_matches(receipt, stored, root, base):
        return None
    if stored.get("model") != MODEL or stored.get("reasoning") != REASONING:
        raise ReviewError("retained input has an unexpected review configuration")
    return stored

from __future__ import annotations
import review_command_io

from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
from local_review_state import ReviewError, strict_json


SCHEMA_VERSION = 1


RECEIPT_RELATIVE = Path("tmp/full-check-admission/receipt.json")


PREFLIGHT_COMMAND = ("bun", "scripts/html/harness-contract-cli.ts")


SOURCE_STATIC_COMMAND = (
    "bun", "run", "moon", "--concurrency", "3", "exec", "krr:source-static",
    "--on-failure", "continue", "--no-actions",
)


TRUSTED_BOT = "chatgpt-codex-connector[bot]"


TRUSTED_BOT_ID = 199175422


TRUSTED_BOT_NODE_ID = "BOT_kgDOC98s_g"


def git_head(root: Path) -> str:
    return review_command_io.command(["git", "rev-parse", "HEAD"], root).strip()


def worktree_clean(root: Path) -> bool:
    return not review_command_io.command(["git", "status", "--porcelain=v1", "--untracked-files=normal"], root)


def input_digest(root: Path) -> str:
    tracked = review_command_io.command(["git", "ls-files", "-z"], root).split("\0")
    digest = hashlib.sha256()
    for relative in sorted(path for path in tracked if path and not path.startswith("tmp/")):
        path = root / relative
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def receipt_path(root: Path) -> Path:
    return root / RECEIPT_RELATIVE


def preflight_snapshot(root: Path) -> Mapping[str, object]:
    return {
        "actual_head_sha": git_head(root),
        "input_digest": input_digest(root),
        "worktree_clean": worktree_clean(root),
    }


def record_preflight(
    root: Path,
    *,
    before: Mapping[str, object],
    after: Mapping[str, object],
    stdout: str,
    returncode: int,
    requires_clean: bool,
) -> Mapping[str, object]:
    """Persist the one preflight process already run by the full-check runner.

    This intentionally does not execute a second harness command.  The receipt is
    only useful when that exact process succeeded and its input remains current.
    """
    if set(before) != {"actual_head_sha", "input_digest", "worktree_clean"}:
        raise ReviewError("限定事前検査の開始snapshotが不正です")
    if set(after) != {"actual_head_sha", "input_digest", "worktree_clean"}:
        raise ReviewError("限定事前検査の終了snapshotが不正です")
    if before != after:
        raise ReviewError("限定事前検査の入力、HEADまたは作業treeが実行中に変化しました")
    payload: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "actual_head_sha": before["actual_head_sha"],
        "worktree_clean": before["worktree_clean"],
        "requires_clean": requires_clean,
        "input_digest_before": before["input_digest"],
        "input_digest_after": after["input_digest"],
        "pipeline": {
            "command": list(PREFLIGHT_COMMAND),
            "exit_code": returncode,
            "stdout_sha256": hashlib.sha256(stdout.encode("utf-8")).hexdigest(),
        },
    }
    target = receipt_path(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def verify_receipt(
    root: Path, current: Mapping[str, object] | None = None
) -> Mapping[str, object]:
    current = preflight_snapshot(root) if current is None else current
    flags: dict[str, object] = {
        "receipt_present": receipt_path(root).is_file(),
        "actual_head_sha": current["actual_head_sha"],
        "worktree_clean": current["worktree_clean"],
    }
    if flags["receipt_present"] is not True:
        return flags
    try:
        value = strict_json(receipt_path(root).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ReviewError):
        flags["receipt_valid"] = False
        return flags
    if not isinstance(value, dict) or value.get("schema_version") != SCHEMA_VERSION:
        flags["receipt_valid"] = False
        return flags
    flags["receipt_valid"] = True
    flags["input_digest_matches"] = (
        value.get("input_digest_before") == current["input_digest"]
        and value.get("input_digest_after") == current["input_digest"]
    )
    pipeline = value.get("pipeline")
    flags["pipeline_passed"] = (
        isinstance(pipeline, dict)
        and pipeline.get("command") == list(PREFLIGHT_COMMAND)
        and type(pipeline.get("exit_code")) is int
        and pipeline.get("exit_code") == 0
    )
    flags["receipt_head_matches_checkout"] = value.get("actual_head_sha") == flags["actual_head_sha"]
    flags["worktree_state_matches"] = value.get("worktree_clean") == flags["worktree_clean"]
    flags["requires_clean"] = value.get("requires_clean")
    flags["clean_requirement_satisfied"] = (
        flags["requires_clean"] is False
        or (flags["requires_clean"] is True and flags["worktree_clean"] is True)
    )
    return flags


def receipt_accepted(flags: Mapping[str, object]) -> bool:
    return all(
        flags.get(name) is True
        for name in (
            "receipt_present",
            "receipt_valid",
            "input_digest_matches",
            "pipeline_passed",
            "receipt_head_matches_checkout",
            "worktree_state_matches",
            "clean_requirement_satisfied",
        )
    )

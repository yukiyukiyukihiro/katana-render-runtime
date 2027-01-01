from __future__ import annotations
import check_receipt

from collections.abc import Mapping
import json
from pathlib import Path
import subprocess
import sys
from local_review_state import ReviewError, strict_json
from check_receipt import (
    SCHEMA_VERSION,
    SOURCE_STATIC_COMMAND,
    receipt_accepted,
)


def _receipt_payload(root: Path) -> dict[str, object]:
    try:
        payload = strict_json(check_receipt.receipt_path(root).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ReviewError) as error:
        raise ReviewError("限定事前検査の証跡を読み込めません") from error
    if not isinstance(payload, dict) or payload.get("schema_version") != SCHEMA_VERSION:
        raise ReviewError("限定事前検査の証跡schemaが不正です")
    return payload


def record_source_static(
    root: Path,
    *,
    before: Mapping[str, object],
    after: Mapping[str, object],
    returncode: int,
) -> Mapping[str, object]:
    if set(before) != {"actual_head_sha", "input_digest", "worktree_clean"}:
        raise ReviewError("限定静的検査の開始snapshotが不正です")
    if set(after) != {"actual_head_sha", "input_digest", "worktree_clean"}:
        raise ReviewError("限定静的検査の終了snapshotが不正です")
    if before != after:
        raise ReviewError("限定静的検査の入力、HEADまたは作業treeが実行中に変化しました")
    payload = _receipt_payload(root)
    payload["source_static"] = {
        "command": list(SOURCE_STATIC_COMMAND),
        "exit_code": returncode,
        "source_before": dict(before),
        "source_after": dict(after),
    }
    check_receipt.receipt_path(root).write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def verify_ci_receipt(
    root: Path, current: Mapping[str, object] | None = None
) -> Mapping[str, object]:
    current = check_receipt.preflight_snapshot(root) if current is None else current
    flags = dict(check_receipt.verify_receipt(root, current))
    flags["source_static_present"] = False
    if not receipt_accepted(flags):
        return flags
    try:
        payload = _receipt_payload(root)
    except ReviewError:
        flags["source_static_valid"] = False
        return flags
    source_static = payload.get("source_static")
    flags["source_static_present"] = isinstance(source_static, dict)
    if not isinstance(source_static, dict):
        return flags
    flags["source_static_passed"] = (
        source_static.get("command") == list(SOURCE_STATIC_COMMAND)
        and type(source_static.get("exit_code")) is int
        and source_static.get("exit_code") == 0
    )
    flags["source_static_source_matches"] = (
        source_static.get("source_before") == current
        and source_static.get("source_after") == current
    )
    return flags


def ci_preflight_accepted(flags: Mapping[str, object]) -> bool:
    return receipt_accepted(flags) and flags.get("requires_clean") is True


def ci_receipt_accepted(flags: Mapping[str, object]) -> bool:
    return ci_preflight_accepted(flags) and all(
        flags.get(name) is True
        for name in ("source_static_present", "source_static_passed", "source_static_source_matches")
    )


def run_source_static(root: Path) -> subprocess.CompletedProcess[bytes]:
    before = check_receipt.preflight_snapshot(root)
    if not ci_preflight_accepted(check_receipt.verify_receipt(root, before)):
        raise ReviewError("限定静的検査の前にharness証跡を現在の入力へ束縛できません")
    result = subprocess.run(SOURCE_STATIC_COMMAND, check=False, shell=False, cwd=root)
    after = check_receipt.preflight_snapshot(root)
    try:
        record_source_static(root, before=before, after=after, returncode=result.returncode)
    except ReviewError as error:
        if result.returncode != 0:
            print(
                "限定静的検査の証跡を拒否しましたが、元の終了コードを維持します: "
                f"exit={result.returncode}; {error}",
                file=sys.stderr,
            )
            return result
        raise
    if result.returncode == 0 and not ci_receipt_accepted(verify_ci_receipt(root, after)):
        raise ReviewError("限定静的検査の証跡を現在の入力へ束縛できません")
    return result

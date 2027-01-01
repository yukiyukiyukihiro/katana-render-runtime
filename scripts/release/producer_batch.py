from __future__ import annotations

import json
import os
from pathlib import Path
from typing import NoReturn
from collections.abc import Callable, Mapping, Sequence
import verify_html_performance_evidence as gate

from measurement_limits import BATCH_WORK_BUDGET_SECONDS
from producer_input_types import FilePin


def _row_condition_id(row: Mapping[str, object]) -> str:
    return gate._text(row.get("condition_id"), "measurement condition id")


def _same_arm_identity(left: Mapping[str, object], right: Mapping[str, object]) -> bool:
    return all(left.get(key) == right.get(key)
               for key in ("binary_sha256", "source_snapshot_sha256", "lock_sha256"))


def _checked_requested_ids(
    condition_ids: Sequence[str] | None, limit: int | None,
) -> set[str] | None:
    if condition_ids is None:
        return None
    gate.require(limit is None, "condition ids cannot be combined with batch max conditions")
    gate.require(not isinstance(condition_ids, (str, bytes)) and bool(condition_ids),
                 "condition ids must be a nonempty sequence")
    gate.require(all(isinstance(value, str) and value for value in condition_ids),
                 "condition ids must be nonempty strings")
    selected = set(condition_ids)
    gate.require(len(selected) == len(condition_ids), "condition ids are duplicated")
    return selected


def _select_batch_rows(
    rows: Sequence[gate.JsonObject], completed_ids: set[str], limit: int | None,
    condition_ids: Sequence[str] | None = None,
) -> list[gate.JsonObject]:
    ids = [_row_condition_id(row) for row in rows]
    gate.require(len(ids) == len(set(ids)), "measurement condition ids are duplicated")
    gate.require(completed_ids <= set(ids), "resume batch contains an unknown condition")
    gate.require(limit is None or type(limit) is int and 0 < limit <= 84,
                 "batch max conditions requires a catalog and is between 1 and 84")
    selected = _checked_requested_ids(condition_ids, limit)
    if selected is not None:
        gate.require(selected <= set(ids), "requested condition id is not in the catalog")
        gate.require(not selected & completed_ids,
                     "requested condition id already has a recorded attempt; use a fresh run")
    remaining = [row for row in rows
                 if _row_condition_id(row) not in completed_ids
                 and (selected is None or _row_condition_id(row) in selected)]
    return remaining if limit is None else remaining[:limit]


def _catalog_ordered_attempts(
    catalog_ids: Sequence[str], attempt_ids: Sequence[str], attempts: Sequence[dict[str, FilePin]],
) -> list[dict[str, FilePin]]:
    by_id = dict(zip(attempt_ids, attempts, strict=True))
    catalog = set(catalog_ids)
    gate.require(len(catalog) == len(catalog_ids), "catalog condition ids are duplicated")
    gate.require(len(by_id) == len(attempt_ids), "batch attempts contain duplicate conditions")
    gate.require(by_id.keys() <= catalog, "batch attempts contain an unknown condition")
    return [by_id[condition_id] for condition_id in catalog_ids if condition_id in by_id]


def _batch_mode(
    catalog_manifest_path: Path | None, max_conditions: int | None, resume_batch: Path | None,
) -> bool:
    return catalog_manifest_path is not None or max_conditions is not None or resume_batch is not None


def _batch_deadline(started_at: float, enabled: bool, selected_count: int) -> float | None:
    gate.require(type(selected_count) is int and 0 <= selected_count <= 84, "batch selection count differs")
    # CIの全件計測はworkflowのタイムアウト内で完結させる。
    if selected_count == 84 and os.environ.get("GITHUB_ACTIONS") == "true":
        return None
    periods = min(3, max(1, (selected_count + 8) // 9))
    return started_at + BATCH_WORK_BUDGET_SECONDS * periods if enabled else None


def _batch_formal_acceptance(
    condition_ids: Sequence[str], complete_ids: Sequence[str], policy_accepted: bool,
) -> bool:
    return policy_accepted and len(condition_ids) == 84 and len(complete_ids) == 84


def _seal_failed_batch(
    failure: BaseException, seal: Callable[[], FilePin], summary: gate.JsonObject,
) -> NoReturn:
    seal()
    print(json.dumps(summary))
    raise failure


def _finalize_with_failure_receipt(
    finalize: Callable[[], gate.JsonObject | None],
    failure_seal: Callable[[], object] | None,
) -> gate.JsonObject | None:
    try:
        return finalize()
    except BaseException as error:
        if failure_seal is not None:
            try:
                failure_seal()
            except BaseException as seal_error:
                error.add_note(f"failure receipt could not be saved: {seal_error}")
        raise

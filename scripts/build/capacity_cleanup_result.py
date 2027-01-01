from __future__ import annotations
import capacity_swiftpm

import math
from pathlib import Path

from capacity_values import _array, _integer, _number, _object, _text


def record_cleanup_result(report: object, target: Path, code: int, output: str, dry_run: bool) -> None:
    """Record measured cleanup attempts instead of inferring them from sweep output."""
    report = _object(report, "capacity report")
    current = _integer(report["current_bytes"], "current bytes")
    before_value = report.get("post_clean_bytes", current)
    before_clean = None if before_value is None else _integer(before_value, "pre-clean bytes")
    threshold_value = report["threshold_bytes"]
    threshold = None if threshold_value is None else _number(threshold_value, "threshold bytes")
    maximum_value = report.get("active_sweep_maxsize_bytes", threshold)
    maximum = None if maximum_value is None else _number(maximum_value, "sweep maximum bytes")
    attempts = _array(report.get("cleanup_attempts", []), "cleanup attempts")
    for item in attempts:
        previous = _object(item, "cleanup attempt")
        for field in ("attempt", "exit_code", "actual_removed_bytes"):
            _integer(previous[field], f"cleanup attempt {field}")
        for field in ("pre_clean_bytes", "post_clean_bytes"):
            if previous[field] is not None:
                _integer(previous[field], f"cleanup attempt {field}")
        if previous["maxsize_bytes"] is not None:
            _number(previous["maxsize_bytes"], "cleanup attempt maximum bytes")
        _text(previous["output"], "cleanup attempt output")
        if not isinstance(previous["dry_run"], bool):
            raise RuntimeError("cleanup attempt dry_run must be a boolean")
    report["clean_exitcode"] = code
    post_clean = capacity_swiftpm.size_bytes(target)
    attempt_removed = max(before_clean - post_clean, 0) if before_clean is not None and post_clean is not None else 0
    report["cleanup_attempts"] = attempts
    attempts.append({
        "attempt": len(attempts) + 1,
        "maxsize_bytes": maximum,
        "exit_code": code,
        "output": output,
        "pre_clean_bytes": before_clean,
        "post_clean_bytes": post_clean,
        "actual_removed_bytes": attempt_removed,
        "dry_run": dry_run,
    })
    report["clean_output"] = "\n".join(
        f"attempt {attempt['attempt']} ({attempt['maxsize_bytes']}B): {attempt['output']}"
        for item in attempts for attempt in [_object(item, "cleanup attempt")]
    )
    report["post_clean_bytes"] = post_clean
    report["actual_removed_bytes"] = max(current - post_clean, 0) if post_clean is not None else 0
    report["cleanup_goal_bytes"] = maximum
    report["cleanup_goal_reached"] = (
        post_clean is not None and maximum is not None and post_clean <= maximum
    )
    report["remaining_over_capacity"] = threshold is not None and (
        post_clean is None or post_clean > threshold
    )
    if code != 0:
        report["cleanup_status"] = "failed"
    elif dry_run:
        report["cleanup_status"] = "dry-run"
    elif post_clean is None:
        report["cleanup_status"] = "metric-unavailable"
    elif maximum is not None and not report["cleanup_goal_reached"]:
        report["cleanup_status"] = "incomplete"
    elif report["remaining_over_capacity"]:
        report["cleanup_status"] = "incomplete"
    else:
        report["cleanup_status"] = "completed"


def _safe_incomplete_cleanup_below_hardcap(report: object) -> bool:
    """固定hardcap以下の実整理だけを、goal未達のまま安全に許可する。"""
    value = _object(report, "capacity report")
    threshold = value.get("threshold_bytes")
    post_clean = value.get("post_clean_bytes")
    if (value.get("cleanup_status") != "incomplete" or value.get("cleanup_goal_reached") is not False
            or not isinstance(value.get("clean_exitcode"), int)
            or isinstance(value.get("clean_exitcode"), bool) or value.get("clean_exitcode") != 0
            or value.get("metric_available") is not True
            or value.get("remaining_over_capacity") is not False
            or isinstance(threshold, bool) or not isinstance(threshold, (int, float))
            or threshold <= 0
            or not math.isfinite(threshold) or isinstance(post_clean, bool)
            or not isinstance(post_clean, int) or post_clean < 0 or post_clean > threshold):
        return False
    attempts = value.get("cleanup_attempts")
    finite = value.get("finite_cleanup")
    if not isinstance(attempts, list) or not attempts or not isinstance(finite, dict) or "error" in finite:
        return False
    if not all(isinstance(item, dict)
               and isinstance(item.get("exit_code"), int)
               and not isinstance(item.get("exit_code"), bool)
               and item.get("dry_run") is False
               for item in attempts):
        return False
    first = _object(attempts[0], "first cleanup attempt")
    if first.get("exit_code") == 1:
        if (first.get("classification") != "closed-inactive-shortfall"
                or first.get("no_mutation") is not True
                or first.get("output") != "insufficient closed inactive artifact capacity; active profiles retained"
                or first.get("maxsize_bytes") != value.get("cleanup_goal_bytes")
                or first.get("pre_clean_bytes") != value.get("current_bytes")
                or first.get("pre_clean_bytes") != first.get("post_clean_bytes")
                or first.get("actual_removed_bytes") != 0):
            return False
        if first.get("staged_paths") != [] or first.get("invalidated_profiles") != []:
            return False
        attempts = attempts[1:]
    if not attempts or not all(item.get("exit_code") == 0 for item in attempts):
        return False
    last_attempt = _object(attempts[-1], "cleanup attempt")
    last_post = last_attempt.get("post_clean_bytes")
    return isinstance(last_post, int) and not isinstance(last_post, bool) and last_post == post_clean

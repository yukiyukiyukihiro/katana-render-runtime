from __future__ import annotations
import capacity_swiftpm

import hashlib
import json
import os
import math
import re
from pathlib import Path
import cargo_capacity_guard_state as capacity_state

from capacity_policy import CAPACITY_METRIC, CAPACITY_METRIC_VERSION, JsonObject
from capacity_values import _object, _text


def load_state(path: Path, expected_sha256: str | None = None) -> JsonObject:
    if expected_sha256 is not None:
        if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
            raise RuntimeError("expected capacity state SHA256 is invalid")
        if path.is_symlink():
            raise RuntimeError("refusing symlink expected capacity state")
        try:
            raw = path.read_bytes()
        except OSError as error:
            raise RuntimeError("expected capacity state is unavailable") from error
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise RuntimeError("capacity state SHA256 differs")
        try:
            return _object(json.loads(raw), "capacity state")
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise RuntimeError("expected capacity state is not valid JSON") from error
    try:
        return _object(json.loads(path.read_text()), "capacity state")
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(path: Path, state: JsonObject) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
    os.replace(temporary, path)


def state_identity(path: Path) -> tuple[int, int, str] | None:
    """Admission中のstate inodeと内容を固定し、変更検出に使う。"""
    if path.is_symlink():
        raise RuntimeError(f"refusing symlink state: {path}")
    try:
        before = path.stat()
        raw = path.read_bytes()
        after = path.stat()
    except FileNotFoundError:
        return None
    identity = (before.st_dev, before.st_ino, hashlib.sha256(raw).hexdigest())
    if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) != (
        before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns
    ):
        raise RuntimeError("capacity state changed while reading")
    return identity


def validate_recorded_baseline(state: JsonObject, target: Path) -> int | float | None:
    recorded_target = state.get("target")
    if "baseline_bytes" in state and not isinstance(recorded_target, str):
        raise RuntimeError("capacity baseline requires its recorded target")
    if "baseline_bytes" in state and (
        state.get("metric") != CAPACITY_METRIC or state.get("metric_version") != CAPACITY_METRIC_VERSION
    ):
        raise RuntimeError("capacity baseline metric is missing or obsolete")
    if recorded_target and Path(_text(recorded_target, "capacity target")).resolve() != target:
        raise RuntimeError("capacity state belongs to a different target")
    baseline = state.get("baseline_bytes")
    if baseline is not None and (isinstance(baseline, bool) or not isinstance(baseline, (int, float))
                                 or not math.isfinite(baseline) or baseline <= 0):
        raise RuntimeError("capacity baseline must be a finite positive number")
    return baseline if isinstance(baseline, (int, float)) and not isinstance(baseline, bool) else None


def inspect(root: Path, target: Path, state_path: Path, factor: float,
            expected_state_sha256: str | None = None) -> JsonObject:
    state = load_state(state_path, expected_state_sha256)
    try:
        capacity_state.validate_state(state, root, target)
    except ValueError as error:
        raise RuntimeError("invalid capacity state") from error
    baseline = validate_recorded_baseline(state, target)
    current = capacity_swiftpm.size_bytes(target)
    if current is None:
        return {"target": str(target), "metric": CAPACITY_METRIC, "metric_version": CAPACITY_METRIC_VERSION, "metric_available": False, "current_bytes": None, "baseline_bytes": baseline, "factor": factor, "threshold_bytes": None, "over_capacity": False, "state": str(state_path)}
    threshold = baseline * factor if isinstance(baseline, (int, float)) else None
    return {"target": str(target), "metric": CAPACITY_METRIC, "metric_version": CAPACITY_METRIC_VERSION, "metric_available": True, "current_bytes": current, "baseline_bytes": baseline, "factor": factor, "threshold_bytes": threshold, "over_capacity": threshold is not None and current > threshold, "state": str(state_path)}

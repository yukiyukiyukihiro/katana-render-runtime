"""Pure validation and construction helpers for capacity guard state records."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from cargo_capacity_guard_state_construction import (
    JsonObject as JsonObject, METRIC as METRIC, METRIC_VERSION as METRIC_VERSION,
    REFERENCE_BASELINE_BYTES as REFERENCE_BASELINE_BYTES,
    REFERENCE_FACTOR as REFERENCE_FACTOR, REFERENCE_ID as REFERENCE_ID,
    REFERENCE_OBSERVED_AT as REFERENCE_OBSERVED_AT, REFERENCE_POLICY as REFERENCE_POLICY,
    REFERENCE_SCHEMA as REFERENCE_SCHEMA,
    REFERENCE_SOURCE_SAMPLES_SHA256 as REFERENCE_SOURCE_SAMPLES_SHA256,
    REFERENCE_STATE_PATH as REFERENCE_STATE_PATH,
    REFERENCE_THRESHOLD_BYTES as REFERENCE_THRESHOLD_BYTES, SCHEMA as SCHEMA,
    _canonical_root_target as _canonical_root_target, _finite_number as _finite_number,
    _integer as _integer, _object as _object,
)
from cargo_capacity_guard_state_construction import _SHA256, _exact_keys, _policy_path


def _load_policy(root: Path) -> tuple[JsonObject, str]:
    path = _policy_path(root)
    try:
        raw = path.read_bytes()
        policy = _object(json.loads(raw), "reference policy")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("reference policy is not valid JSON") from error
    expected_keys = {
        "schema", "id", "baseline_bytes", "factor", "metric", "metric_version",
        "baseline_observed_at", "source_samples_sha256",
    }
    _exact_keys(policy, expected_keys, "reference policy")
    if policy["schema"] != REFERENCE_SCHEMA or policy["id"] != REFERENCE_ID:
        raise ValueError("reference policy identity differs")
    baseline = _integer(policy["baseline_bytes"], "reference baseline", positive=True)
    factor = _finite_number(policy["factor"], "reference factor")
    observed_at = _finite_number(policy["baseline_observed_at"], "reference time", positive=True)
    if (baseline != REFERENCE_BASELINE_BYTES or factor != REFERENCE_FACTOR
            or observed_at != REFERENCE_OBSERVED_AT):
        raise ValueError("reference policy does not match the fixed baseline")
    metric_version = _integer(policy["metric_version"], "reference metric version")
    if policy["metric"] != METRIC or metric_version != METRIC_VERSION:
        raise ValueError("reference metric differs")
    source_sha = policy["source_samples_sha256"]
    if (not isinstance(source_sha, str) or _SHA256.fullmatch(source_sha) is None
            or source_sha != REFERENCE_SOURCE_SAMPLES_SHA256):
        raise ValueError("reference source samples digest is invalid")
    return policy, hashlib.sha256(raw).hexdigest()


def validate_state(value: object, root: Path, target: Path) -> JsonObject:
    """Validate v2 records; pass legacy unversioned dictionaries through unchanged."""
    state = _object(value, "capacity state")
    if "schema" not in state:
        if "kind" in state or "reference" in state:
            raise ValueError("versioned capacity state is missing its schema")
        return state
    if state["schema"] != SCHEMA:
        raise ValueError("unknown capacity state schema")
    kind = state.get("kind")
    base_keys = {
        "schema", "kind", "target", "baseline_bytes", "factor", "metric",
        "metric_version", "baseline_observed_at",
    }
    if kind == "runner_measurement":
        _exact_keys(state, base_keys, "runner measurement")
        _canonical_root_target(root, target, allow_missing_target=True)
    elif kind == "repository_reference":
        _exact_keys(state, base_keys | {"reference"}, "repository reference")
        canonical_root, _ = _canonical_root_target(
            root, target, allow_missing_target=True, require_default_target=True
        )
        reference = _object(state["reference"], "reference")
        _exact_keys(reference, {"policy", "sha256", "id"}, "reference")
        if reference["policy"] != REFERENCE_POLICY or reference["id"] != REFERENCE_ID:
            raise ValueError("reference identity differs")
        digest = reference["sha256"]
        if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
            raise ValueError("reference digest is invalid")
        policy, actual_digest = _load_policy(canonical_root)
        if digest != actual_digest:
            raise ValueError("reference policy digest differs")
        for key in ("baseline_bytes", "factor", "metric", "metric_version", "baseline_observed_at"):
            if state[key] != policy[key] or isinstance(state[key], bool):
                raise ValueError(f"reference state {key} differs from policy")
    else:
        raise ValueError("unknown capacity state kind")
    recorded_target = state["target"]
    if not isinstance(recorded_target, str) or recorded_target != str(target):
        raise ValueError("capacity state target differs")
    _integer(state["baseline_bytes"], "baseline bytes", positive=True)
    factor = _finite_number(state["factor"], "factor")
    if factor <= 1:
        raise ValueError("factor must be greater than one")
    metric_version = _integer(state["metric_version"], "metric version")
    if state["metric"] != METRIC or metric_version != METRIC_VERSION:
        raise ValueError("capacity metric differs")
    _finite_number(state["baseline_observed_at"], "baseline time", positive=True)
    return state


def create_runner_measurement(
    root: Path, target: Path, measured_bytes: int, observed_at: float,
    factor: float = REFERENCE_FACTOR,
) -> JsonObject:
    """Build a runner measurement only from values supplied by the caller."""
    canonical_root, canonical_target = _canonical_root_target(root, target, allow_missing_target=False)
    if canonical_root != root:
        raise ValueError("root must be canonical")
    _integer(measured_bytes, "measured bytes", positive=True)
    _finite_number(observed_at, "observed time", positive=True)
    _finite_number(factor, "factor")
    if factor <= 1:
        raise ValueError("factor must be greater than one")
    return {
        "schema": SCHEMA, "kind": "runner_measurement", "target": str(canonical_target),
        "baseline_bytes": measured_bytes, "factor": factor, "metric": METRIC,
        "metric_version": METRIC_VERSION, "baseline_observed_at": observed_at,
    }


def create_repository_reference(root: Path, target: Path) -> JsonObject:
    """Build a pinned reference state from the repository policy, without writing state."""
    canonical_root, canonical_target = _canonical_root_target(
        root, target, allow_missing_target=True, require_default_target=True
    )
    if canonical_root != root:
        raise ValueError("root must be canonical")
    policy, digest = _load_policy(canonical_root)
    return {
        "schema": SCHEMA, "kind": "repository_reference", "target": str(canonical_target),
        "baseline_bytes": policy["baseline_bytes"], "factor": policy["factor"],
        "metric": policy["metric"], "metric_version": policy["metric_version"],
        "baseline_observed_at": policy["baseline_observed_at"],
        "reference": {"policy": REFERENCE_POLICY, "sha256": digest, "id": REFERENCE_ID},
    }

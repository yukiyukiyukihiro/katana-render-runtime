from __future__ import annotations

import math
import re
import stat
from pathlib import Path
from typing import cast


SCHEMA = "krr-capacity-state-v2"


REFERENCE_SCHEMA = "krr-capacity-reference-v2"


METRIC = "unique-inode-allocated-bytes"


METRIC_VERSION = 1


REFERENCE_POLICY = "scripts/build/capacity-reference.json"


REFERENCE_ID = "krr-v0.4.24-fixed-capacity-v2"


REFERENCE_STATE_PATH = "tmp/.cargo-capacity-guard-v2.json"


REFERENCE_BASELINE_BYTES = 7_680 * 1024**2


REFERENCE_FACTOR = 2.0


REFERENCE_THRESHOLD_BYTES = int(REFERENCE_BASELINE_BYTES * REFERENCE_FACTOR)


REFERENCE_OBSERVED_AT = 1_795_088_119.546789


REFERENCE_SOURCE_SAMPLES_SHA256 = "17d79da95608a345358f86cfe0d943518127e23a4d6e4248950cf8f3e5025034"


_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


JsonObject = dict[str, object]


def _object(value: object, label: str) -> JsonObject:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError(f"{label} must be an object")
    return cast(JsonObject, value)


def _exact_keys(value: JsonObject, keys: set[str], label: str) -> None:
    if value.keys() != keys:
        raise ValueError(f"{label} has unexpected or missing keys")


def _integer(value: object, label: str, *, positive: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or (positive and value <= 0):
        raise ValueError(f"{label} must be a positive integer")
    return value


def _finite_number(value: object, label: str, *, positive: bool = False) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be finite")
    try:
        finite = math.isfinite(value)
    except OverflowError as error:
        raise ValueError(f"{label} must be finite") from error
    if not finite:
        raise ValueError(f"{label} must be finite")
    if positive and value <= 0:
        raise ValueError(f"{label} must be positive")
    return value


def _canonical_root_target(
    root: Path,
    target: Path,
    *,
    allow_missing_target: bool,
    require_default_target: bool = False,
) -> tuple[Path, Path]:
    if not root.is_absolute() or ".." in root.parts:
        raise ValueError("root must be canonical and absolute")
    canonical_root = root.resolve(strict=True)
    if canonical_root != root or not canonical_root.is_dir():
        raise ValueError("root must be a canonical directory")
    if not target.is_absolute() or ".." in target.parts:
        raise ValueError("target must be canonical and absolute")
    expected = canonical_root / "target"
    try:
        relative_target = target.relative_to(canonical_root)
    except ValueError as error:
        raise ValueError("target must be inside repository root") from error
    if not relative_target.parts:
        raise ValueError("target must be a strict descendant of repository root")
    if require_default_target and target != expected:
        raise ValueError("reference target must be root/target")
    cursor = canonical_root
    for part in target.relative_to(canonical_root).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError("target must not contain symlinks")
    if target.exists() and not target.is_dir():
        raise ValueError("target must be a directory")
    if not target.exists() and not allow_missing_target:
        raise ValueError("runner target must exist")
    return canonical_root, target


def _policy_path(root: Path) -> Path:
    policy = root / REFERENCE_POLICY
    cursor = root
    for part in Path(REFERENCE_POLICY).parts:
        cursor /= part
        if cursor.is_symlink():
            raise ValueError("reference policy path must not contain symlinks")
    try:
        mode = policy.stat(follow_symlinks=False).st_mode
    except OSError as error:
        raise ValueError("reference policy is unavailable") from error
    if not stat.S_ISREG(mode):
        raise ValueError("reference policy must be a regular file")
    return policy

from __future__ import annotations

import hashlib
import json
import re
import stat
from collections.abc import Mapping
from pathlib import Path
from cargo_capacity_guard import (
    JsonObject, _integer, _number, _object, _text,
)
from cargo_capacity_guard_state import (
    REFERENCE_BASELINE_BYTES as BASELINE, REFERENCE_FACTOR,
    REFERENCE_THRESHOLD_BYTES as THRESHOLD,
)
from native_observation_format import digest, exact, require


def canonical(value: object, *, regular: bool = False) -> Path:
    text = _text(value, "canonical path")
    path = Path(text)
    require(path.is_absolute() and str(path) == text and ".." not in path.parts,
            "path must be absolute without traversal")
    require(path.resolve() == path, "path is not canonical")
    for ancestor in (path, *path.parents):
        require(not ancestor.is_symlink(), "symlink path component")
    if regular:
        require(stat.S_ISREG(path.lstat().st_mode), "path is not a regular file")
    return path


def file_record(path: Path) -> JsonObject:
    canonical(str(path), regular=True)
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "file changed during observation")
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)}


def validate_record(value: object, *, expected: Path | None = None) -> JsonObject:
    record = exact(value, {"path", "sha256", "size"}, "file record")
    path_text = _text(record["path"], "file path")
    digest(record["sha256"])
    require(_integer(record["size"], "file size") >= 0, "negative file size")
    if expected is not None:
        require(path_text == str(expected), "file path differs from required role")
    path = canonical(path_text, regular=True)
    require(file_record(path) == record, "pinned file changed")
    return record


def identity(path: Path) -> JsonObject:
    record = file_record(path)
    value = path.stat()
    return {**record, "device": value.st_dev, "inode": value.st_ino,
            "mtimeNs": str(value.st_mtime_ns), "ctimeNs": str(value.st_ctime_ns)}


def environment_digest(environment: Mapping[str, str]) -> str:
    raw = json.dumps(dict(environment), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def environment_record(value: object) -> dict[str, str]:
    return {key: _text(item, "environment value") for key, item in _object(value, "environment").items()}


def decimal(value: object, label: str) -> int:
    text = _text(value, label)
    require(re.fullmatch(r"0|[1-9][0-9]*", text) is not None, label + " is not decimal ns")
    return int(text)


def source_digest(records: list[JsonObject]) -> str:
    material = "".join(f"{row['path']}\0{row['sha256']}\0{row['size']}\n" for row in records)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def protected_identity(value: object) -> JsonObject:
    record = exact(value, {"path", "sha256", "size", "dev", "ino", "mode"}, "protected identity")
    pin = validate_record({name: record[name] for name in ("path", "sha256", "size")})
    actual = Path(_text(pin["path"], "protected path")).stat()
    for key, expected in (("dev", actual.st_dev), ("ino", actual.st_ino), ("mode", actual.st_mode)):
        require(_integer(record[key], "protected " + key) == expected, "protected identity differs")
    return record


def policy(target: Path) -> JsonObject:
    return {"metric": "unique-inode-allocated-bytes", "metric_version": 1,
            "baseline_bytes": BASELINE, "factor": int(REFERENCE_FACTOR), "threshold_bytes": THRESHOLD,
            "target": str(target)}


def validate_capacity_limit_report(report: JsonObject, target: Path) -> None:
    for key, expected in policy(target).items():
        actual = report.get(key)
        if isinstance(expected, int):
            require(_number(actual, key) == expected, "capacity " + key + " differs")
        else:
            require(actual == expected, "capacity " + key + " differs")
    require(report.get("metric_available", True) is True and report.get("over_capacity") is False,
            "capacity metric unavailable or over capacity")
    require(0 <= _integer(report.get("current_bytes"), "current bytes") <= THRESHOLD,
            "capacity current bytes invalid")


def validate_capacity_report(report: JsonObject, target: Path) -> None:
    validate_capacity_limit_report(report, target)
    require(not report.get("removed") and report.get("cleanup_status", "not-needed") == "not-needed",
            "native observation requires capacity without cleanup")

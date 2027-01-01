from __future__ import annotations
import review_command_io

import hashlib
import json
from pathlib import Path
from local_review_state import ReviewError
from check_authority import HEAD_PATTERN, _read_stable_file, _stat_identity, _validate_object_json


def _report_snapshot(path: Path) -> tuple[str, tuple[int, int, int, int, int, int]] | None:
    try:
        contents, metadata = _read_stable_file(path)
    except ReviewError as error:
        if isinstance(error.__cause__, FileNotFoundError):
            return None
        raise
    return hashlib.sha256(contents).hexdigest(), _stat_identity(metadata)


def _decimal(value: int) -> str:
    if value < 0:
        raise ReviewError("wall clock returned a negative nanosecond value")
    return str(value)


def _head(root: Path) -> str:
    value = review_command_io.command(["git", "rev-parse", "HEAD"], root).strip()
    if not HEAD_PATTERN.fullmatch(value):
        raise ReviewError("Git HEAD has an unexpected format")
    return value


def _report_text(contents: bytes) -> str:
    try:
        value = contents.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ReviewError("Moon report is not UTF-8") from error
    _validate_object_json(value, "Moon report")
    return value


def _make_verification_request(
    preflight_text: str,
    report_text: str,
    report_sha256: str,
    input_sha256_before: dict[str, str],
    input_sha256_after: dict[str, str],
    head_before: str,
    head_after: str,
    started_ns: int,
    finished_ns: int,
    report_mtime_ns: int,
) -> str:
    request = {
        "schema": 1,
        "preflightText": preflight_text,
        "reportText": report_text,
        "reportSha256": report_sha256,
        "inputSha256Before": input_sha256_before,
        "inputSha256After": input_sha256_after,
        "headBefore": head_before,
        "headAfter": head_after,
        "startedNs": _decimal(started_ns),
        "finishedNs": _decimal(finished_ns),
        "reportMtimeNs": _decimal(report_mtime_ns),
    }
    return json.dumps(request, ensure_ascii=False, separators=(",", ":"))


def _validate_success_proof(
    raw_text: str,
    report_sha256: str,
    input_sha256: dict[str, str],
    head: str,
    started_ns: int,
    finished_ns: int,
    report_mtime_ns: int,
) -> None:
    proof = _validate_object_json(raw_text, "Moon success proof")
    expected = {
        "schema": 1,
        "status": "verified",
        "reportSha256": report_sha256,
        "inputSha256": input_sha256,
        "head": head,
        "startedNs": _decimal(started_ns),
        "finishedNs": _decimal(finished_ns),
        "reportMtimeNs": _decimal(report_mtime_ns),
    }
    if set(proof) != set(expected) or type(proof.get("schema")) is not int or proof != expected:
        raise ReviewError("Moon verification proof does not match this invocation")

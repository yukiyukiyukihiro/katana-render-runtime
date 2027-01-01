from __future__ import annotations
import coverage_local_policy

import json
import os
import sys
import uuid
from pathlib import Path
from typing import cast
import native_coverage_result as coverage_result
import native_coverage_local_anchor as local_anchor
from coverage_local_policy import (
    _commands, _fixed_coverage_policy,
)
from coverage_local_sources import (
    JsonObject, KEY_SCHEMA, LocalCoverageError, _digest, _json_bytes, _producer_domains,
)


def _identity(repo: Path, producer: str, source_state: JsonObject, *,
              context_phase: str | None = None) -> JsonObject:
    _producer_domains(producer)
    _fixed_coverage_policy()
    context = coverage_local_policy._local_context(repo)
    if context_phase is not None:
        print(json.dumps({"coverageContext": {
            "producer": producer,
            "phase": context_phase,
            "cacheable": context["cacheable"],
            "hostSha256": _digest(context["host"]),
            "toolsSha256": _digest(context["tools"]),
            "environmentSha256": context["environmentSha256"],
            "resourcesSha256": context["resourcesSha256"],
            "hostContextSha256": context["hostContextSha256"],
        }}), file=sys.stderr, flush=True)
    command_rows = _commands(repo, producer)
    context_digest = cast(str, context["hostContextSha256"])
    payload: JsonObject = {
        "schema": KEY_SCHEMA,
        "producer": producer,
        "coverageInputDigest": source_state["coverageInputDigest"],
        "contextDigest": context_digest,
        "environmentDigest": coverage_local_policy._execution_environment_digest(),
        "commands": command_rows,
        "coveragePolicy": {"linePercent": 100, "unmeasuredLines": 0},
    }
    return {
        **payload,
        "identitySha256": _digest(payload),
        "cacheable": context["cacheable"],
    }


def _bound_identity(repo: Path, producer: str, source_state: JsonObject, *,
                    prepare_anchor: bool = True, context_phase: str | None = None) -> JsonObject:
    base = _identity(repo, producer, source_state, context_phase=context_phase)
    base_digest = cast(str, base["identitySha256"])
    try:
        epoch = ((local_anchor.prepare if prepare_anchor else local_anchor.read_epoch)(
            repo, producer, base_digest) if base["cacheable"] is True else None)
    except ValueError as error:
        raise LocalCoverageError("local coverage anchor identity differs") from error
    payload = {
        key: value
        for key, value in base.items()
        if key not in {"identitySha256", "cacheable"}
    }
    payload.update(
        {
            "baseIdentitySha256": base_digest,
            "anchorEpoch": epoch,
            "cacheable": base["cacheable"] is True and epoch is not None,
        }
    )
    return {**payload, "identitySha256": _digest(payload)}


def _paths(repo: Path, producer: str) -> dict[str, Path]:
    stem = producer
    directory = repo / coverage_result.REPORT_DIRECTORY
    return {
        "probe": directory / f"{stem}-local-probe.json",
        "run": directory / f"{stem}-local-run.json",
        "receipt": directory / f"{stem}-local-result.json",
    }


def _ensure_report_directory(repo: Path) -> None:
    cursor = repo
    for part in Path(coverage_result.REPORT_DIRECTORY).parts:
        cursor /= part
        try:
            cursor.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as error:
            raise LocalCoverageError(
                "local coverage output directory is unavailable"
            ) from error
        try:
            cursor.lstat()
        except OSError as error:
            raise LocalCoverageError(
                "local coverage output directory is unavailable"
            ) from error
        if cursor.is_symlink() or not cursor.is_dir():
            raise LocalCoverageError(
                "local coverage output path must contain only real directories"
            )


def _read_json_bytes(path: Path, label: str) -> bytes:
    try:
        if path.is_symlink() or not path.is_file():
            raise LocalCoverageError(f"{label} must be a regular non-symlink file")
        return path.read_bytes()
    except OSError as error:
        raise LocalCoverageError(f"{label} is unavailable or invalid JSON") from error


def _read_json(path: Path, label: str) -> object:
    try:
        return json.loads(_read_json_bytes(path, label))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise LocalCoverageError(f"{label} is unavailable or invalid JSON") from error


def _write_atomic(path: Path, value: object) -> None:
    directory = path.parent
    if directory.is_symlink() or not directory.is_dir():
        raise LocalCoverageError(
            "local coverage output directory must be a real directory"
        )
    if path.is_symlink():
        raise LocalCoverageError("local coverage output must not be a symlink")
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(_json_bytes(value))
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()

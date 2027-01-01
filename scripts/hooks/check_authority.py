from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import stat
from local_review_state import ReviewError, strict_json


VERIFY_COMMAND = ["bun", "scripts/html/harness-contract-cli.ts", "--verify-moon-run"]


REPORT_RELATIVE_PATH = Path(".moon/cache/runReport.json")


LOCK_RELATIVE_PATH = Path(".moon/cache/krr-terminal-report.lock")


AUTHORITY_REGISTRY_PATH = "scripts/html/moon-authority-inputs.json"


REQUIRED_AUTHORITY_BOOTSTRAP_PATHS = {
    AUTHORITY_REGISTRY_PATH,
    "scripts/html/harness-contract-cli.ts",
    "scripts/hooks/run_parallel_checks.py",
    "scripts/hooks/full_check_admission.py",
}


SHA256_PATTERN = re.compile(r"[0-9a-f]{64}\Z")


HEAD_PATTERN = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def _stat_identity(value: os.stat_result) -> tuple[int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def _read_stable_file(path: Path) -> tuple[bytes, os.stat_result]:
    try:
        before_path = path.lstat()
        if not stat.S_ISREG(before_path.st_mode):
            raise ReviewError(f"expected regular file: {path}")
        with path.open("rb") as source:
            before_fd = os.fstat(source.fileno())
            if _stat_identity(before_fd) != _stat_identity(before_path):
                raise ReviewError(f"file changed before read: {path}")
            contents = source.read()
            after_fd = os.fstat(source.fileno())
        after_path = path.lstat()
    except OSError as error:
        raise ReviewError(f"unable to read file: {path}") from error

    identity = _stat_identity(before_fd)
    if identity != _stat_identity(after_fd) or identity != _stat_identity(after_path):
        raise ReviewError(f"file changed during read: {path}")
    if len(contents) != before_fd.st_size:
        raise ReviewError(f"short file read: {path}")
    return contents, after_fd


def _authority_paths(root: Path) -> tuple[str, ...]:
    contents, _metadata = _read_stable_file(root / AUTHORITY_REGISTRY_PATH)
    try:
        envelope = strict_json(contents.decode("utf-8"))
    except (UnicodeDecodeError, ReviewError) as error:
        raise ReviewError("Moon authority registry is invalid JSON") from error
    if (
        not isinstance(envelope, dict)
        or set(envelope) != {"schema", "inputs"}
        or type(envelope.get("schema")) is not int
        or envelope["schema"] != 1
    ):
        raise ReviewError("Moon authority registry has an invalid schema")
    inputs = envelope["inputs"]
    if not isinstance(inputs, dict) or not inputs:
        raise ReviewError("Moon authority registry inputs must be a non-empty object")
    paths = tuple(inputs)
    if any(type(value) is not bool or value is not True for value in inputs.values()):
        raise ReviewError("Moon authority registry entries must be true")
    for name in paths:
        if (
            not isinstance(name, str)
            or not name
            or "\\" in name
            or PurePosixPath(name).is_absolute()
            or PurePosixPath(name).as_posix() != name
            or any(part in {"", ".", ".."} for part in name.split("/"))
        ):
            raise ReviewError("Moon authority registry contains an unsafe path")
    if not REQUIRED_AUTHORITY_BOOTSTRAP_PATHS.issubset(paths):
        raise ReviewError("Moon authority registry omits a bootstrap authority")
    return paths


def _authority_sha256(root: Path, authority_paths: tuple[str, ...] | None = None) -> dict[str, str]:
    paths = _authority_paths(root) if authority_paths is None else authority_paths
    return {
        name: hashlib.sha256(_read_stable_file(root / name)[0]).hexdigest()
        for name in paths
    }


def _validate_object_json(raw_text: str, label: str) -> dict[str, object]:
    value = strict_json(raw_text)
    if not isinstance(value, dict):
        raise ReviewError(f"invalid {label}: expected JSON object")
    return value


def _preflight_authority(
    raw_text: str,
    current: dict[str, str],
    authority_paths: tuple[str, ...],
) -> None:
    envelope = _validate_object_json(raw_text, "preflight")
    if set(envelope) != {"schema", "staticContractOnly", "errors", "moonRunContract"}:
        raise ReviewError("preflight fields differ from the accepted schema")
    if type(envelope["schema"]) is not int or envelope["schema"] != 1:
        raise ReviewError("preflight schema is unsupported")
    if envelope["staticContractOnly"] is not True:
        raise ReviewError("preflight is not a static contract result")
    errors = envelope["errors"]
    if not isinstance(errors, list) or not all(isinstance(error, str) for error in errors):
        raise ReviewError("preflight errors field is invalid")
    if errors:
        raise ReviewError(f"preflight contract failed: {'; '.join(errors)}")

    contract = envelope["moonRunContract"]
    if not isinstance(contract, dict):
        raise ReviewError("Moon run contract is invalid")
    input_sha256 = contract.get("inputSha256")
    if not isinstance(input_sha256, dict) or set(input_sha256) != set(authority_paths):
        raise ReviewError("preflight authority set differs from the exact required inputs")
    if any(not isinstance(value, str) or not SHA256_PATTERN.fullmatch(value) for value in input_sha256.values()):
        raise ReviewError("preflight authority contains an invalid SHA-256")
    if input_sha256 != current:
        raise ReviewError("preflight authority SHA-256 differs from current files")

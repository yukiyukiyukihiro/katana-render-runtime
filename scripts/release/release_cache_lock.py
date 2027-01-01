from __future__ import annotations

import json
import os
import stat
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


PRODUCER = "automation-performance-bootstrap-test"


REPORT_RELATIVE = "tmp/quality/automation-release-test-cache/results.json"


LOCK_RELATIVE = ".moon/cache/automation-release-test-cache.lock"


REPORT_SCHEMA = "krr-release-unittest-results-v1"


class AutomationReleaseTestCacheError(RuntimeError):
    """Raised when a fixed release-unit result cannot be safely reused."""


@contextmanager
def _locks(repo: Path) -> Iterator[None]:
    hooks = str(Path(__file__).resolve().parents[1] / "hooks")
    sys.path.insert(0, hooks)
    try:
        from local_review_lock import review_lock
        from local_review_state import ReviewError
    finally:
        sys.path.remove(hooks)
    try:
        path = repo / LOCK_RELATIVE
        path.parent.mkdir(parents=True, exist_ok=True)
        with review_lock(path):
            yield
    except ReviewError as error:
        raise AutomationReleaseTestCacheError(str(error)) from error


def _read_report(repo: Path, path: Path | None = None) -> bytes | None:
    path = repo / REPORT_RELATIVE if path is None else path
    try:
        if path.parent.resolve(strict=True) != path.parent:
            return None
        metadata = path.lstat()
        if (
            stat.S_ISLNK(metadata.st_mode)
            or not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or stat.S_IMODE(metadata.st_mode) != 0o600
        ):
            return None
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as source:
            opened = os.fstat(source.fileno())
            if opened.st_dev != metadata.st_dev or opened.st_ino != metadata.st_ino:
                return None
            value = source.read()
    except OSError:
        return None
    try:
        report = json.loads(value)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    cases = report.get("cases") if isinstance(report, dict) else None
    if (
        not isinstance(report, dict)
        or set(report) != {"schema", "cases"}
        or report.get("schema") != REPORT_SCHEMA
        or not isinstance(cases, list)
        or not cases
    ):
        return None
    identifiers: set[str] = set()
    for case in cases:
        if (
            not isinstance(case, dict)
            or set(case) != {"id", "status"}
            or not isinstance(case.get("id"), str)
            or not case["id"]
            or case["id"] in identifiers
            or case.get("status") not in ("passed", "skipped")
        ):
            return None
        identifiers.add(case["id"])
    return value

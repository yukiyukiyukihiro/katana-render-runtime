"""Reuse a trusted pass for KRR's fixed release Python unit-test lane."""
from __future__ import annotations
import release_cache_lock

import os
import stat
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
import native_coverage_local_anchor as anchor
from release_cache_lock import (
    AutomationReleaseTestCacheError as AutomationReleaseTestCacheError,
    LOCK_RELATIVE as LOCK_RELATIVE, PRODUCER as PRODUCER, REPORT_RELATIVE as REPORT_RELATIVE,
    REPORT_SCHEMA as REPORT_SCHEMA, _locks as _locks,
)
from release_cache_lock import _read_report


def _run_tests(repo: Path, environment: dict[str, str]) -> int:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "scripts/release",
            "-p",
            "*_test.py",
            "--failfast",
        ],
        cwd=repo,
        env=environment,
        check=False,
    )
    return completed.returncode


def _write_report(
    repo: Path, interpreter: str, environment: dict[str, str], report_path: Path
) -> int:
    completed = subprocess.run(
        [interpreter, "scripts/release/automation_release_test_cases.py", str(report_path)],
        cwd=repo,
        env=environment,
        check=False,
    )
    return completed.returncode


def _private_result_base(repo: Path) -> Path:
    base = repo / "tmp/quality/automation-release-test-cache"
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    metadata = base.lstat()
    if base.resolve(strict=True) != base or not stat.S_ISDIR(metadata.st_mode):
        raise AutomationReleaseTestCacheError("release unit-test result base is unsafe")
    return base


def _replace_report(repo: Path, temporary: Path, report: bytes) -> None:
    destination = repo / REPORT_RELATIVE
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if _read_report(repo, temporary) != report:
        raise AutomationReleaseTestCacheError("release unit-test temporary report changed")
    os.replace(temporary, destination)
    if _read_report(repo) != report:
        raise AutomationReleaseTestCacheError("release unit-test report replacement failed")


def ensure(
    repo: Path,
    interpreter: str,
    environment: dict[str, str],
    identity: Callable[[], str | None],
    *,
    verify_only: bool = False,
) -> int:
    """Return the fixed lane's exit code; reuse only same-input anchored results."""
    root = repo.resolve(strict=True)
    with release_cache_lock._locks(root):
        before = identity()
        if before is None:
            return 2 if verify_only else _run_tests(root, environment)
        if verify_only:
            try:
                epoch = anchor.read_epoch(root, PRODUCER, before)
            except ValueError:
                print("Release Python tests: cached inputs differ", file=sys.stderr)
                return 2
        else:
            epoch = anchor.prepare(root, PRODUCER, before)
        if epoch is None:
            return 2 if verify_only else _run_tests(root, environment)
        report = _read_report(root)
        if report is not None and anchor.verify(root, PRODUCER, before, epoch, report):
            if identity() == before:
                print("Release Python tests: reused verified successful result", file=sys.stderr)
                return 0
            if not verify_only:
                anchor.invalidate(root, PRODUCER, before, epoch)
            return 1
        if verify_only:
            print("Release Python tests: verified successful result unavailable", file=sys.stderr)
            return 2
        if not anchor.begin_runtime_script(root, PRODUCER, before, epoch):
            raise AutomationReleaseTestCacheError("release unit-test anchor conflict")
        base = _private_result_base(root)
        with tempfile.TemporaryDirectory(prefix=".run-", dir=base) as directory:
            temporary = Path(directory) / "results.json"
            status = _write_report(root, interpreter, environment, temporary)
            if status != 0:
                anchor.invalidate(root, PRODUCER, before, epoch)
                return status
            report = _read_report(root, temporary)
            if identity() != before:
                anchor.invalidate(root, PRODUCER, before, epoch)
                return 1
            if report is None:
                anchor.invalidate(root, PRODUCER, before, epoch)
                return 0
            _replace_report(root, temporary, report)
            if not anchor.commit(root, PRODUCER, before, epoch, report):
                raise AutomationReleaseTestCacheError("release unit-test anchor commit failed")
            if not anchor.verify(root, PRODUCER, before, epoch, report) or identity() != before:
                anchor.invalidate(root, PRODUCER, before, epoch)
                return 1
            return 0

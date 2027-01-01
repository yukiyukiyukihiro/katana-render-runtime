from __future__ import annotations
import check_authority
import check_preflight
import check_run_report

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import time
from local_review_lock import review_lock
from local_review_state import ReviewError
from check_authority import _preflight_authority, _read_stable_file, _stat_identity
from check_authority import (
    AUTHORITY_REGISTRY_PATH as AUTHORITY_REGISTRY_PATH,
    LOCK_RELATIVE_PATH as LOCK_RELATIVE_PATH,
    REPORT_RELATIVE_PATH as REPORT_RELATIVE_PATH,
    VERIFY_COMMAND as VERIFY_COMMAND,
    _authority_paths as _authority_paths,
    _authority_sha256 as _authority_sha256,
)
from check_run_report import _make_verification_request, _report_snapshot, _report_text
from check_run_report import _head as _head, _validate_success_proof as _validate_success_proof


def run_checks(jobs: int) -> int:
    if jobs < 1:
        raise ValueError("jobs must be at least 1")

    try:
        root = Path(__file__).resolve().parents[2]
        if Path.cwd().resolve() != root:
            raise ReviewError("run the KRR checks from the repository root")

        authority_paths = _authority_paths(root)
        input_sha256_before = check_authority._authority_sha256(root, authority_paths)
        head_before = check_run_report._head(root)
        preflight = check_preflight.run_preflight(root)
        if preflight.returncode != 0:
            return preflight.returncode
        _preflight_authority(preflight.stdout, input_sha256_before, authority_paths)

        lock_path = root / check_authority.LOCK_RELATIVE_PATH
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with review_lock(lock_path):
            report_path = root / check_authority.REPORT_RELATIVE_PATH
            prior_report = _report_snapshot(report_path)
            started_ns = time.time_ns()
            if prior_report is not None and prior_report[1][4] >= started_ns:
                raise ReviewError("previous Moon report mtime overlaps this invocation")
            moon_command = [
                "bun",
                "run",
                "moon",
                "--concurrency",
                str(jobs),
                "exec",
                "krr:coverage",
                "--on-failure",
                "bail",
                "--no-actions",
            ]
            result = subprocess.run(
                moon_command,
                check=False,
                shell=False,
                cwd=root,
            )
            finished_ns = time.time_ns()
            if result.returncode != 0:
                return result.returncode

            input_sha256_after = check_authority._authority_sha256(root, authority_paths)
            head_after = check_run_report._head(root)
            if input_sha256_after != input_sha256_before or head_after != head_before:
                raise ReviewError("repository authority files or HEAD changed during Moon execution")

            contents, report_metadata = _read_stable_file(report_path)
            report_text = _report_text(contents)
            report_sha256 = hashlib.sha256(contents).hexdigest()
            if prior_report is not None and report_sha256 == prior_report[0]:
                raise ReviewError("Moon report bytes did not change during this invocation")
            if not started_ns < report_metadata.st_mtime_ns <= finished_ns:
                raise ReviewError("Moon report mtime is outside this invocation")

            verification_request = _make_verification_request(
                preflight.stdout,
                report_text,
                report_sha256,
                input_sha256_before,
                input_sha256_after,
                head_before,
                head_after,
                started_ns,
                finished_ns,
                report_metadata.st_mtime_ns,
            )
            before_verify_sha256 = check_authority._authority_sha256(root, authority_paths)
            before_verify_head = check_run_report._head(root)
            if before_verify_sha256 != input_sha256_before or before_verify_head != head_before:
                raise ReviewError("repository authority changed before Moon verification")
            verification = subprocess.run(
                VERIFY_COMMAND,
                input=verification_request,
                check=False,
                shell=False,
                cwd=root,
                capture_output=True,
                text=True,
            )
            if verification.returncode != 0:
                if verification.stderr:
                    sys.stderr.write(verification.stderr)
                return verification.returncode
            if verification.stderr:
                sys.stderr.write(verification.stderr)
            _validate_success_proof(
                verification.stdout,
                report_sha256,
                input_sha256_before,
                head_before,
                started_ns,
                finished_ns,
                report_metadata.st_mtime_ns,
            )

            after_verify_sha256 = check_authority._authority_sha256(root, authority_paths)
            after_verify_head = check_run_report._head(root)
            if after_verify_sha256 != input_sha256_before or after_verify_head != head_before:
                raise ReviewError("repository authority changed during Moon verification")
            verified_contents, verified_metadata = _read_stable_file(report_path)
            if (
                hashlib.sha256(verified_contents).hexdigest() != report_sha256
                or _stat_identity(verified_metadata) != _stat_identity(report_metadata)
            ):
                raise ReviewError("Moon report changed during verification")
    except ReviewError as error:
        message = str(error)
        if message == "another local review is active; do not start recursive reviews":
            message = "another KRR terminal-report check is active"
        print(f"quality-check report rejected: {message}", file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError) as error:
        print(f"quality-check execution failed: {error}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the fixed KRR Moon check project.")
    parser.add_argument("--jobs", type=int, default=3)
    arguments = parser.parse_args()
    if arguments.jobs < 1:
        parser.error("--jobs must be at least 1")
    return run_checks(arguments.jobs)


if __name__ == "__main__":
    raise SystemExit(main())

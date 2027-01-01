#!/usr/bin/env python3
from __future__ import annotations
import local_review_state
import review_command_io
import review_parameters
import review_process
import review_topic

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import cast
from local_review_contract import receipt_payload, validate_review
from local_review_lock import review_lock
from local_review_state import ReviewError, canonical, digest
from local_review_state import resolve_remote_name, strict_json
from review_parameters import arguments
from review_parameters import (
    REVIEW_ANALYSIS_SECONDS as REVIEW_ANALYSIS_SECONDS,
    REVIEW_TIMEOUT_SECONDS as REVIEW_TIMEOUT_SECONDS,
    review_prompt as review_prompt,
)
from review_input_schema import json_object as json_object
from review_topic import (
    build_inputs as build_inputs,
    issue_numbers as issue_numbers,
    requirements_path as requirements_path,
)
from review_history import retained_context_payload
from review_history import branch_identity as branch_identity, retained_inputs as retained_inputs
from review_process import (
    compact_input as compact_input,
    read_receipt as read_receipt,
    review_command as review_command,
    run_review_process as run_review_process,
)


def invoke_review(root: Path, directory: Path, inputs: dict[str, object]) -> dict[str, object]:
    result_path = directory / "result.json"
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment["KRR_LOCAL_REVIEW_ACTIVE"] = "1"
    payload = review_process.compact_input(root, inputs)
    deadline = datetime.now(timezone.utc) + timedelta(seconds=REVIEW_ANALYSIS_SECONDS)
    payload["review_budget"] = {"process_timeout_seconds": review_parameters.REVIEW_TIMEOUT_SECONDS,
                                "analysis_seconds": REVIEW_ANALYSIS_SECONDS,
                                "analysis_deadline_utc": deadline.isoformat()}
    prompt = review_prompt() + "\n固定入力:\n" + canonical(payload).decode()
    diagnostic = directory.parent / "last-codex-stderr.log"
    reviewed_head_sha = review_command_io.command(
        ["git", "rev-parse", "--verify", "--end-of-options", "HEAD^{commit}"], root
    ).strip()
    atomic_json(directory.parent / "last-input.json", inputs)
    atomic_json(
        directory.parent / "last-input-context.json",
        retained_context_payload(root, inputs, reviewed_head_sha),
    )
    try:
        returncode = review_process.run_review_process(review_command(root, result_path), root, environment, prompt, diagnostic)
    except subprocess.TimeoutExpired as error:
        raise ReviewError(f"Codex review exceeded {review_parameters.REVIEW_TIMEOUT_SECONDS}s; no receipt accepted; inspect {diagnostic}") from error
    if returncode:
        raise ReviewError(f"Codex review failed (exit {returncode}); inspect {diagnostic}")
    if not result_path.is_file() or result_path.stat().st_size > 1024 * 1024:
        raise ReviewError("Codex did not return a bounded structured review")
    review: object = strict_json(result_path.read_text())
    retained = directory.parent / "last-review.json"
    atomic_json(retained, review)
    try:
        validate_review(review, inputs)
    except ReviewError as error:
        raise ReviewError(f"{error}; findings retained in {retained}") from error
    return cast("dict[str, object]", review)


def atomic_json(path: Path, value: object) -> None:
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as output:
        output.write(canonical(value))
        temporary = Path(output.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def obtain_receipt(root: Path, args: argparse.Namespace, path: Path, inputs: dict[str, object], numbers: list[int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.parent / "review.lock"
    with review_lock(lock):
        with tempfile.TemporaryDirectory(prefix="codex-", dir=path.parent) as directory:
            reviewed_head_sha = review_command_io.command(
                ["git", "rev-parse", "--verify", "--end-of-options", "HEAD^{commit}"], root
            ).strip()
            review = invoke_review(root, Path(directory), inputs)
        current_head_sha = review_command_io.command(
            ["git", "rev-parse", "--verify", "--end-of-options", "HEAD^{commit}"], root
        ).strip()
        if current_head_sha != reviewed_head_sha:
            raise ReviewError("HEAD changed during review; receipt was not accepted")
        if review_topic.build_inputs(root, args, numbers) != inputs:
            raise ReviewError("review input changed during review; receipt was not accepted")
        atomic_json(path.with_suffix(".review.json"), review)
        atomic_json(path, receipt_payload(inputs, review, reviewed_head_sha))
        read_receipt(path, inputs, root)


def run(args: argparse.Namespace) -> int:
    if os.environ.get("KRR_LOCAL_REVIEW_ACTIVE") == "1":
        raise ReviewError("nested local review/check is prohibited")
    if os.environ.get("CI", "").lower() == "true" or os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        print("Local review SKIP in CI: existing cloud/native quality gates remain required.")
        return 0
    root = review_command_io.repository_root()
    remote = getattr(args, "remote", None) or os.environ.get("REVIEW_REMOTE") or "origin"
    remote_name = resolve_remote_name(root, remote)
    if not getattr(args, "base", None):
        args.base = os.environ.get("REVIEW_BASE") or f"{remote_name}/master"
    path = local_review_state.cache_path(root, args.receipt)
    numbers = review_topic.issue_numbers(root, args, path)
    args.requirements = review_topic.requirements_path(root, args, path, numbers)
    inputs = review_topic.build_inputs(root, args, numbers)
    if args.print_input:
        print(json.dumps({"input_sha256": digest(inputs), "inputs": inputs}, ensure_ascii=True))
        return 0
    try:
        read_receipt(path, inputs, root)
        if review_topic.build_inputs(root, args, numbers) != inputs:
            raise ReviewError("review input changed during receipt reuse")
        print(f"Local review REUSE {digest(inputs)}; full quality gate remains required.")
        return 0
    except (OSError, ReviewError) as error:
        if args.check_receipt:
            raise ReviewError(f"local review receipt rejected: {error}") from error
        print("Local review receipt missing/invalid/stale; starting read-only High review.")
    obtain_receipt(root, args, path, inputs, numbers)
    print(f"Local review PASS {digest(inputs)}; full quality gate remains required.")
    return 0


def main() -> int:
    try:
        return run(arguments())
    except (OSError, ReviewError, subprocess.SubprocessError) as error:
        print(f"Local review rejected: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

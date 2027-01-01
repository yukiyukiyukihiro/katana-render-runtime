from __future__ import annotations
import review_command_io
import review_parameters

import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
from local_review_contract import MODEL, REASONING, validate_receipt
from local_review_windows_job import run_review_process as run_windows_review_process
from local_review_state import ReviewError, digest
from local_review_state import strict_json
from review_parameters import SCHEMA
from review_input_schema import json_object


def read_receipt(path: Path, inputs: dict[str, object], root: Path) -> dict[str, object]:
    receipt = json_object(strict_json(path.read_text()), "receipt")
    result = validate_receipt(receipt, inputs)
    provenance = json_object(receipt["provenance"], "receipt provenance")
    reviewed_head = provenance["reviewed_head_sha"]
    if not isinstance(reviewed_head, str):
        raise ReviewError("invalid receipt reviewed HEAD SHA")
    try:
        review_command_io.command(["git", "merge-base", "--is-ancestor", reviewed_head, "HEAD"], root)
    except ReviewError as error:
        raise ReviewError(
            "receipt provenance rejected: reviewed HEAD is not verifiably in current HEAD ancestry"
        ) from error
    original = strict_json(path.with_suffix(".review.json").read_text())
    if original != result:
        raise ReviewError("receipt differs from the original structured review")
    return result


def review_command(root: Path, result: Path) -> list[str]:
    return ["rtk", "proxy", "codex", "exec", "--ignore-user-config", "--ephemeral",
            "--sandbox", "read-only", "--model", MODEL,
            "-c", f'model_reasoning_effort="{REASONING}"', "--color", "never",
            "--cd", str(root), "--output-schema", str(SCHEMA),
            "--output-last-message", str(result), "-"]


def compact_input(root: Path, inputs: dict[str, object]) -> dict[str, object]:
    source = json_object(inputs["source"], "review source")
    base = source["base_sha"]
    if not isinstance(base, str):
        raise ReviewError("invalid review base SHA")
    changes = {}
    selections = {"head": ["diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--"],
                  "working": ["diff", "--no-renames", "--name-only", "-z", base, "--"],
                  "staged": ["diff", "--cached", "--no-renames", "--name-only", "-z", base, "--"],
                  "untracked": ["ls-files", "--others", "--exclude-standard", "-z"]}
    for key, selection in selections.items():
        changes[key] = sorted(set(review_command_io.command(["git", *selection], root).split("\0")) - {""})
    return {"input_sha256": digest(inputs), "base_sha": base,
            "source_snapshot_sha256": digest(inputs["source"]), "changes": changes,
            "issues": inputs["issues"], "requirements": inputs["requirements"],
            "gate_configuration": inputs["gate_configuration"],
            "model": inputs["model"], "reasoning": inputs["reasoning"]}


def terminate_review_process(process: subprocess.Popen[str]) -> None:
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        process.kill()
    process.communicate()


def run_review_process(arguments: list[str], root: Path, environment: dict[str, str], prompt: str, diagnostic: Path) -> int:
    process = None
    process_group_cleaned = False
    cleanup_in_progress = False
    previous_handlers = {}
    deferred_cleanup_signals = []

    def terminate_parent(signum: int, _frame: object) -> None:
        if cleanup_in_progress:
            deferred_cleanup_signals.append(signum)
            return
        raise SystemExit(128 + signum)

    def cleanup_process() -> None:
        nonlocal cleanup_in_progress, process_group_cleaned
        if process is None or process_group_cleaned:
            return
        # cleanup中の再signalでwrapperのreapが中断されないよう、元のキャンセルを記録する。
        cleanup_in_progress = True
        try:
            terminate_review_process(process)
            process_group_cleaned = True
        finally:
            cleanup_in_progress = False
        if deferred_cleanup_signals and sys.exc_info()[0] is None:
            raise SystemExit(128 + deferred_cleanup_signals[0])

    manage_signals = os.name == "posix" and threading.current_thread() is threading.main_thread()
    managed_signals = []
    previous_signal_mask = None
    if manage_signals:
        managed_signals = [signal.SIGTERM, signal.SIGINT, signal.SIGHUP]
        if hasattr(signal, "SIGQUIT"):
            managed_signals.append(signal.SIGQUIT)
        for signum in managed_signals:
            previous_handlers[signum] = signal.signal(signum, terminate_parent)
    try:
        if os.name == "nt":
            return run_windows_review_process(
                arguments, root, environment, prompt, diagnostic, review_parameters.REVIEW_TIMEOUT_SECONDS
            )
        with diagnostic.open("w") as errors:
            if manage_signals:
                # 子プロセス生成直後のシグナルを親で受け、必ず子グループの後始末へ進む。
                previous_signal_mask = signal.pthread_sigmask(
                    signal.SIG_BLOCK, set(managed_signals)
                )
            try:
                process = subprocess.Popen(
                    arguments, cwd=root, env=environment, stdin=subprocess.PIPE, text=True,
                    stdout=subprocess.DEVNULL, stderr=errors, start_new_session=True,
                )
            finally:
                if manage_signals and previous_signal_mask is not None:
                    signal.pthread_sigmask(signal.SIG_SETMASK, previous_signal_mask)
                    previous_signal_mask = None
            try:
                process.communicate(prompt, timeout=review_parameters.REVIEW_TIMEOUT_SECONDS)
            except BaseException:
                cleanup_process()
                raise
            return process.returncode
    finally:
        try:
            cleanup_process()
        finally:
            for signum, handler in previous_handlers.items():
                signal.signal(signum, handler)

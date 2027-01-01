from __future__ import annotations
import local_review_state
import review_command_io
import review_repository
import review_snapshot

import argparse
import hashlib
import os
from pathlib import Path
import re
from local_review_contract import MODEL, REASONING
from local_review_state import ReviewError
from local_review_state import requirements_context, resolve_remote_name, strict_json
from verify_push_issue import issue_numbers as referenced_issue_numbers
from review_parameters import SCHEMA, review_prompt
from review_input_schema import input_issue_numbers, json_object
from review_history import retained_context_matches, retained_inputs
from review_process import read_receipt


def issue_numbers(root: Path, args: argparse.Namespace, receipt: Path) -> list[int]:
    numbers: list[int] = args.issue
    configured = os.environ.get("REVIEW_ISSUE", "")
    if not numbers and configured:
        if not re.fullmatch(r"[1-9][0-9]*(?:[ ,]+[1-9][0-9]*)*", configured):
            raise ReviewError("REVIEW_ISSUE must contain positive Issue numbers")
        numbers = [int(number) for number in re.split(r"[ ,]+", configured)]
    if not numbers:
        messages = review_command_io.command(["git", "log", "--format=%B", f"{args.base}..HEAD", "--"], root)
        references = referenced_issue_numbers(messages, "HiroyukiFuruno/katana-render-runtime")
        if len(references) > 1:
            receipt_numbers: set[int] | None = None
            if receipt.exists():
                try:
                    stored = json_object(strict_json(receipt.read_text()), "receipt")
                    stored_inputs = json_object(stored["inputs"], "receipt inputs")
                    read_receipt(receipt, stored_inputs, root)
                    receipt_numbers = set(input_issue_numbers(stored_inputs))
                except (OSError, ReviewError, KeyError, TypeError):
                    receipt_numbers = None
            if receipt_numbers != references:
                raise ReviewError("multiple branch Issues; set REVIEW_ISSUE explicitly")
        numbers = sorted(references)
    if not numbers:
        base = getattr(args, "base", None) or os.environ.get("REVIEW_BASE")
        retained = retained_inputs(receipt, root=root, base=base)
        if retained is not None:
            numbers = input_issue_numbers(retained)
    if not numbers and receipt.exists():
        stored = json_object(strict_json(receipt.read_text()), "receipt")
        try:
            stored_inputs = json_object(stored["inputs"], "receipt inputs")
            read_receipt(receipt, stored_inputs, root)
            if retained_context_matches(receipt, stored_inputs, root, base):
                numbers = input_issue_numbers(stored_inputs)
        except (KeyError, TypeError) as error:
            raise ReviewError("receipt Issue identity is invalid") from error
    if not numbers or any(type(number) is not int or number < 1 for number in numbers):
        raise ReviewError("set REVIEW_ISSUE or pass --issue for the current requirements")
    return sorted(set(numbers))


def build_inputs(root: Path, args: argparse.Namespace, numbers: list[int]) -> dict[str, object]:
    remote = getattr(args, "remote", None) or os.environ.get("REVIEW_REMOTE") or "origin"
    remote_name = resolve_remote_name(root, remote)
    base = getattr(args, "base", None) or os.environ.get("REVIEW_BASE") or f"{remote_name}/master"
    remote_url = getattr(args, "remote_url", None) or os.environ.get("REVIEW_REMOTE_URL")
    selected_url = remote_url or (remote if remote.startswith(("git@", "ssh://", "https://", "http://")) else None)
    return {"schema": 1, "repository": "HiroyukiFuruno/katana-render-runtime",
            "review_remote": remote_name,
            "review_remote_url_sha256": hashlib.sha256(selected_url.encode()).hexdigest() if selected_url else None,
            "source": review_snapshot.source_snapshot(root, base),
            "issues": review_repository.issue_context(root, numbers, remote, selected_url),
            "requirements": requirements_context(root, args.requirements),
            "gate_configuration": local_review_state.gate_configuration(root),
            "model": MODEL, "reasoning": REASONING,
            "schema_sha256": hashlib.sha256(SCHEMA.read_bytes()).hexdigest(),
            "prompt_sha256": hashlib.sha256(review_prompt().encode()).hexdigest()}


def requirements_path(root: Path, args: argparse.Namespace, receipt: Path, numbers: list[int]) -> str | None:
    requested: object = args.requirements
    if requested is not None:
        if not isinstance(requested, str):
            raise ReviewError("requirements path is invalid")
        return requested
    if "REVIEW_REQUIREMENTS" in os.environ:
        configured = os.environ["REVIEW_REQUIREMENTS"]
        if not configured.strip():
            raise ReviewError("REVIEW_REQUIREMENTS must identify a requirements file")
        return configured
    base = getattr(args, "base", None) or os.environ.get("REVIEW_BASE")
    retained = retained_inputs(receipt, numbers, root=root, base=base)
    if retained is not None and sorted(input_issue_numbers(retained)) == sorted(numbers):
        stored = retained
    elif receipt.exists():
        payload: object = strict_json(receipt.read_text())
        if not isinstance(payload, dict) or not isinstance(payload.get("inputs"), dict):
            raise ReviewError("stored requirements cannot be recovered from an invalid receipt")
        stored = json_object(payload["inputs"], "receipt inputs")
        read_receipt(receipt, stored, root)
        if sorted(input_issue_numbers(stored)) != sorted(numbers):
            return None
        if not retained_context_matches(receipt, stored, root, base):
            return None
    else:
        return None
    if sorted(input_issue_numbers(stored)) != sorted(numbers):
        return None
    requirements = stored.get("requirements")
    if requirements is None:
        return None
    path_value: object = requirements.get("path") if isinstance(requirements, dict) else None
    if not isinstance(path_value, str):
        raise ReviewError("stored requirements path is invalid")
    requirements_context(root, path_value)
    return path_value

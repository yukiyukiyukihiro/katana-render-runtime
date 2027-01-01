from __future__ import annotations
import producer_pins

import os
import platform
from pathlib import Path
from collections.abc import Mapping, Sequence
import verify_html_performance_evidence as gate

from producer_context import file_state
from producer_environment import _environment_sha256
from producer_input_types import FilePin
from worker_attempt_files import write_exclusive


BATCH_RECEIPT_SCHEMA = "krr-html-performance-batch-receipt-v1"
BATCH_RECEIPT_SCHEMA_V2 = "krr-html-performance-batch-receipt-v2"


def _receipt_file_pin(value: object, label: str) -> FilePin:
    pin = gate._object(value, label)
    path = Path(gate._text(pin.get("path"), label + " path"))
    checksum = gate._text(pin.get("sha256"), label + " SHA")
    producer_pins._pinned_file(path, checksum)
    return {"path": str(path), "sha256": checksum}


def _attempt_condition_id(bundle: gate.Bundle, attempt: Mapping[str, object]) -> str:
    expected = bundle.json(attempt["expected"])
    catalog = gate._object(expected.get("catalogCondition"), "batch catalog condition")
    return gate._text(catalog.get("condition_id"), "batch condition id")


def write_batch_receipt(
    output: Path,
    *,
    head: str,
    source_before: FilePin,
    source_end: FilePin,
    context_before: FilePin,
    context_end: FilePin,
    build_artifacts: Mapping[str, FilePin],
    build_pins: Sequence[FilePin],
    condition_ids: Sequence[str],
    complete_condition_ids: Sequence[str],
    policy_accepted: bool,
    attempts: Sequence[Mapping[str, FilePin]],
    bundle: Path,
    catalog_validation: FilePin | None = None,
    epoch_context: FilePin | None = None,
) -> FilePin:
    ordered_ids = list(condition_ids)
    complete_ids = list(complete_condition_ids)
    gate.require(len(ordered_ids) == len(set(ordered_ids)), "batch condition ids are duplicated")
    gate.require(set(complete_ids) <= set(ordered_ids),
                 "batch complete condition is outside the batch")
    batch_attempts = [dict(attempt) for attempt in attempts]
    receipt: gate.JsonObject = {
        "schema": BATCH_RECEIPT_SCHEMA_V2 if catalog_validation is not None else BATCH_RECEIPT_SCHEMA,
        "status": "closed",
        "formalAccepted": epoch_context is None and policy_accepted and len(complete_ids) == 84 and len(ordered_ids) == 84,
        "policyAccepted": policy_accepted,
        "head": head,
        "conditionIds": ordered_ids,
        "completeConditionIds": complete_ids,
        "source": {"before": source_before, "end": source_end},
        "contexts": {"before": context_before, "end": context_end},
        "buildArtifacts": dict(build_artifacts),
        "buildPins": list(build_pins),
        "attempts": batch_attempts,
        "bundle": {"path": str((bundle / "bundle.json").resolve()),
                    "sha256": gate.sha256(bundle / "bundle.json")},
    }
    if catalog_validation is not None:
        receipt["catalogCaptureValidationRef"] = catalog_validation
    if epoch_context is not None:
        receipt["epochContextRef"] = epoch_context
    return write_exclusive(output / "batch-receipt.json", receipt)


def _complete_batch_attempts(
    bundle: gate.Bundle,
    attempts: Sequence[dict[str, FilePin]],
    complete_ids: Sequence[str],
) -> list[dict[str, FilePin]]:
    selected = [attempt for attempt in attempts
                if _attempt_condition_id(bundle, attempt) in set(complete_ids)]
    gate.require(len(selected) == len(complete_ids),
                 "batch complete condition ids are duplicated")
    actual_ids = [_attempt_condition_id(bundle, attempt) for attempt in selected]
    gate.require(actual_ids == list(complete_ids),
                 "batch complete condition order differs from attempts")
    return selected


def _reassessment_candidates(bundle: gate.Bundle,
                             attempts: Sequence[dict[str, FilePin]]) -> list[dict[str, FilePin]]:
    candidates: list[dict[str, FilePin]] = []
    for attempt in attempts:
        expected = bundle.json(attempt["expected"])
        result = bundle.json(attempt["result"])
        policy = gate._object(result.get("policy"), "condition policy")
        records = policy.get("phaseRecords")
        required = len(gate.PHASES) * (25 if result.get("comparisonStatus") == "nonComparable" else 50)
        if ("memoryPolicy" in result and "memoryRetentionRef" in expected
                and type(records) is int and records == required
                and not result.get("failure") and not result.get("endpointFailure")):
            candidates.append(attempt)
    return candidates


def _validate_live_epoch_inputs(context_value: gate.JsonObject, root: Path,
                                environment: Mapping[str, str]) -> None:
    """Recheck every recorded file and runtime environment without repinning it."""
    actual_environment = dict(environment)
    actual_environment["GIT_OPTIONAL_LOCKS"] = "0"
    cargo_home = Path(actual_environment.get("CARGO_HOME", str(Path.home() / ".cargo"))).resolve()
    configs = gate._objects(context_value.get("config"), "epoch config")
    expected_configs = (root / ".cargo/config.toml", root / ".cargo/config",
                        cargo_home / "config.toml", cargo_home / "config")
    gate.require([row.get("path") for row in configs] == [str(path) for path in expected_configs],
                 "partial epoch config inventory differs")
    for section in ("inputs", "config"):
        for row in gate._objects(context_value.get(section), "epoch " + section):
            path = Path(gate._text(row.get("path"), "epoch input path"))
            gate.require(path.is_absolute() and file_state(path) == row,
                         "partial epoch live " + section + " differs")
    preference = gate._object(context_value.get("preference"), "epoch preference")
    preference_path = Path(gate._text(preference.get("path"), "epoch preference path"))
    gate.require(preference_path == Path.home() / ".CFUserTextEncoding"
                 and file_state(preference_path) == preference,
                 "partial epoch live preference differs")
    gate.require(context_value.get("scope") == {"registry": str(cargo_home / "registry"),
                                                 "target": str(root / "target")},
                 "partial epoch live cache scope differs")
    tool = gate._object(context_value.get("toolContext"), "epoch tool context")
    gate.require(set(tool) == {"rustc", "cargo", "platform", "cpuCount", "environmentSha256"}
                 and tool.get("environmentSha256") == _environment_sha256(actual_environment)
                 and tool.get("platform") == platform.platform() and tool.get("cpuCount") == os.cpu_count(),
                 "partial epoch live environment differs")

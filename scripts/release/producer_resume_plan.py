from __future__ import annotations
import producer_pins

import re
from pathlib import Path
from collections.abc import Iterable, Mapping, Sequence
import verify_html_performance_evidence as gate

from measurement_limits import _batch_policy_accepted
from producer_batch import _row_condition_id
from producer_input_types import FilePin
from producer_plan_types import ExpectedPerformance
from producer_receipts import _receipt_file_pin


def _completed_batch_ids(
    resumed_ids: Iterable[str], planned_rows: Sequence[gate.JsonObject],
    completed_rows: Sequence[gate.JsonObject],
    results: Sequence[tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin]],
) -> list[str]:
    gate.require(list(completed_rows) == list(planned_rows[:len(completed_rows)]),
                 "batch completed rows are not a planned prefix")
    gate.require(len(completed_rows) == len(results),
                 "batch completed rows differ from measured results")
    ids = list(resumed_ids)
    for row, (_, _, result, _) in zip(completed_rows, results, strict=True):
        policy = gate._object(result.get("policy"), "condition policy")
        status = result.get("comparisonStatus")
        if (status == "paired" and policy.get("status") is None
                or status == "nonComparable" and policy.get("conditionId") == _row_condition_id(row)):
            if _batch_policy_accepted(None, [result], True):
                ids.append(_row_condition_id(row))
    gate.require(len(ids) == len(set(ids)), "batch complete conditions are duplicated")
    return ids


def _measured_phase_record_count(
    results: Sequence[tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin]],
) -> int:
    count = 0
    for _, _, result, _ in results:
        policy = gate._object(result.get("policy"), "condition policy")
        measured = gate._integer(policy.get("phaseRecords"), "measured phase records")
        gate.require(measured >= 0, "measured phase records must be non-negative")
        count += measured
    return count


def _saved_phase_record_count(results: Sequence[gate.JsonObject]) -> int:
    count = 0
    for result in results:
        policy = gate._object(result.get("policy"), "condition policy")
        measured = gate._integer(policy.get("phaseRecords"), "measured phase records")
        gate.require(measured >= 0, "measured phase records must be non-negative")
        count += measured
    return count


def _resume_condition_plan(
    bundle: gate.Bundle, receipt: Mapping[str, object], condition_id: str,
    expected_plan: gate.JsonObject,
) -> tuple[Path, gate.JsonObject, FilePin]:
    label = re.sub(r"[^a-zA-Z0-9.-]+", "_", condition_id)
    contexts = gate._object(receipt.get("contexts"), "resume context refs")
    context_before = bundle.json(contexts["before"])
    inputs = gate._objects(context_before.get("inputs"), "resume context inputs")
    matches = [row for row in inputs
               if Path(gate._text(row.get("path"), "resume plan path")).parts[-3:]
               == ("conditions", label, "operation-plan.json")]
    gate.require(len(matches) == 1, "resume condition plan is ambiguous or missing")
    row = matches[0]
    gate.require(row.get("exists") is True, "resume condition plan is unavailable")
    pin = _receipt_file_pin(row, "resume condition plan")
    gate.require(pin["path"] in bundle.files, "resume condition plan is absent from bundle")
    plan = bundle.json(pin)
    gate.require(plan.get("conditionId") == condition_id and plan == expected_plan,
                 "resume condition plan differs from current declared plan")
    return Path(pin["path"]), plan, pin


def _resume_context_pin(
    bundle: gate.Bundle, receipt: Mapping[str, object], current: FilePin, previous_pin: FilePin,
) -> FilePin:
    contexts = gate._object(receipt.get("contexts"), "resume context refs")
    previous = bundle.json(contexts["before"])
    rows = gate._objects(previous.get("inputs"), "resumed context inputs")
    matches = [row for row in rows if gate._text(row.get("path"),
               "resumed context input path") == previous_pin["path"]]
    gate.require(len(matches) == 1, "resume context input is ambiguous or missing")
    row = matches[0]
    pin: FilePin = {"path": gate._text(row.get("path"), "resume snapshot path"),
                    "sha256": gate._text(row.get("sha256"), "resume snapshot SHA")}
    gate.require(row.get("exists") is True and pin == previous_pin
                 and pin["sha256"] == current["sha256"],
                 "resume context input differs")
    producer_pins._pinned_file(Path(current["path"]), current["sha256"])
    producer_pins._pinned_file(Path(pin["path"]), pin["sha256"])
    bundle.file(pin)
    return pin


def _resume_candidate_build_proof(bundle: gate.Bundle, receipt: Mapping[str, object]) -> gate.JsonObject:
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    artifact = _receipt_file_pin(artifacts.get("candidate"), "resume candidate build artifact")
    return bundle.json(artifact)


def _resume_candidate_snapshot_pin(bundle: gate.Bundle, receipt: Mapping[str, object]) -> FilePin:
    proof = _resume_candidate_build_proof(bundle, receipt)
    return _receipt_file_pin(proof.get("sourceSnapshotRef"), "resume candidate source snapshot")


def _resume_legacy_source_before(bundle: gate.Bundle, receipt: Mapping[str, object],
                                 initial: gate.JsonObject) -> FilePin:
    proof = _resume_candidate_build_proof(bundle, receipt)
    source = _receipt_file_pin(proof.get("sourceBeforeRef"), "resume candidate source before")
    endpoints = gate._object(receipt.get("source"), "resume source refs")
    endpoint = _receipt_file_pin(endpoints.get("before"), "resume source before")
    gate.require(endpoint["sha256"] == source["sha256"] and bundle.json(source) == initial,
                 "resume candidate source before differs")
    bundle.file(endpoint)
    producer_pins._pinned_file(Path(source["path"]), source["sha256"])
    return source

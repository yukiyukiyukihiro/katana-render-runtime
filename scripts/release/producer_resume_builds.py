from __future__ import annotations

import os
from pathlib import Path
from collections.abc import Mapping, Sequence
import verify_html_performance_evidence as gate
import html_performance_reference as reference
import html_performance_remote_evidence as remote_evidence

from producer_build_identity import ArmBuildResult
from producer_files import _validate_planned_executable
from producer_input_types import ArmPin, FilePin, FixedEpochContextInput
from producer_receipts import BATCH_RECEIPT_SCHEMA_V2, _receipt_file_pin
from producer_resume_plan import _resume_candidate_snapshot_pin, _resume_context_pin


def _resume_fixed_source_pins(
    root: Path, bundle: gate.Bundle, receipt: Mapping[str, object],
    origin: FixedEpochContextInput, *, git_query: gate.GitQuery | None = None,
) -> tuple[FilePin, FilePin]:
    """Select only the original authenticated SDK source; do not certify the live checkout."""
    fixed = remote_evidence.validate_fixed_epoch_candidate_origin(
        origin["directory"], root, origin["manifest_sha256"], origin["artifact_path"],
        origin["artifact_sha256"], origin["head"], git_query=git_query,
    )
    origin_bundle = gate.Bundle(origin["directory"])
    artifact = origin_bundle.relative_reference(origin["artifact_path"], origin["artifact_sha256"])
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    gate.require(_receipt_file_pin(artifacts.get("candidate"), "resume candidate artifact") == artifact
                 and receipt.get("head") == fixed.head, "resume fixed origin identity differs")
    proof = origin_bundle.json(artifact)
    fixed_source = _receipt_file_pin(proof.get("sourceBeforeRef"), "fixed source")
    fixed_snapshot = _receipt_file_pin(proof.get("sourceSnapshotRef"), "fixed snapshot")
    receipt_source = gate._object(receipt.get("source"), "resume source")
    gate.require(_receipt_file_pin(receipt_source.get("before"), "resume source before") == fixed_source
                 and _resume_candidate_snapshot_pin(bundle, receipt) == fixed_snapshot
                 and fixed_snapshot["sha256"] == fixed.snapshot_sha256
                 and proof.get("frozenBinary") == origin["workers"].get("candidate")
                 and gate._object(proof.get("frozenBinary"), "fixed binary").get("sha256")
                 == fixed.binary_sha256,
                 "resume fixed source identity differs")
    origin_bundle.file(fixed_source)
    origin_bundle.file(fixed_snapshot)
    bundle.file(fixed_source)
    gate.require(gate.sha256(root / gate.HARNESS_ROOT / "Cargo.lock") == fixed.lock_sha256,
                 "resume fixed lock differs")
    snapshot = _resume_context_pin(bundle, receipt, fixed_snapshot, fixed_snapshot)
    return fixed_source, snapshot


def _resume_catalog_validation_pin(bundle: gate.Bundle, receipt: Mapping[str, object],
                                   empty_path: Path | None = None) -> FilePin:
    attempts = gate._objects(receipt.get("attempts"), "resume attempts")
    declared = receipt.get("catalogCaptureValidationRef")
    if receipt.get("schema") == BATCH_RECEIPT_SCHEMA_V2:
        pin = _receipt_file_pin(declared, "resume catalog validation")
        bundle.file(pin)
        for attempt in attempts:
            expected = bundle.json(attempt["expected"])
            gate.require(_receipt_file_pin(expected.get("catalogCaptureValidationRef"),
                                           "resume catalog validation") == pin,
                         "resume catalog validation declarations differ")
        return pin
    gate.require(declared is None, "unexpected catalog validation declaration")
    if not attempts:
        gate.require(empty_path is not None, "resume catalog validation declaration is missing")
        contexts = gate._object(receipt.get("contexts"), "resume context refs")
        rows = gate._objects(bundle.json(contexts["before"]).get("inputs"), "resume context inputs")
        matches = [row for row in rows if row.get("path") == str(empty_path)]
        gate.require(len(matches) == 1 and matches[0].get("exists") is True,
                     "resume catalog validation declaration is missing or ambiguous")
        pin = _receipt_file_pin(matches[0], "resume catalog validation")
        bundle.file(pin)
        return pin
    pins = [
        _receipt_file_pin(bundle.json(attempt["expected"]).get("catalogCaptureValidationRef"),
                          "resume catalog validation")
        for attempt in attempts
    ]
    gate.require(all(pin == pins[0] for pin in pins),
                 "resume catalog validation declarations differ")
    return pins[0]


def _resume_builds(
    bundle: gate.Bundle, receipt: Mapping[str, object], attempts: Sequence[Mapping[str, FilePin]],
    *, reference_proof: reference.ReferenceParentProof | None = None,
) -> tuple[dict[str, ArmBuildResult], dict[str, FilePin], list[FilePin]]:
    expected = bundle.json(attempts[0]["expected"]) if attempts else None
    arms = gate._object(expected.get("arms"), "resume expected arms") if expected else None
    baseline = gate.baseline_arm_id(expected) if expected else gate.DEFAULT_BASELINE_ARM_ID
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    builds: dict[str, ArmBuildResult] = {}
    artifact_pins: dict[str, FilePin] = {}
    for role, raw_arm in (("baseline", baseline), ("candidate", "candidate")):
        artifact = _receipt_file_pin(artifacts.get(role), "resume build artifact")
        arm = gate._object(arms.get(raw_arm), "resume expected arm") if arms else None
        if arm is not None:
            gate.require(arm.get("build_artifact_ref") == artifact, "resume build role proof differs")
        proof = bundle.json(artifact)
        binary: FilePin
        if role == "baseline" and reference_proof is not None and reference_proof.transport_sources:
            binary = {"path": str(reference_proof.frozen_binary_path), "sha256": reference_proof.binary_sha256}
            _validate_planned_executable(proof, dict(binary), reference_proof=reference_proof)
            bundle.file(proof.get("frozenBinary"))
            bundle.file(binary)
        else:
            binary = _receipt_file_pin(proof.get("frozenBinary"), "resume frozen binary")
            bundle.file(binary)
        gate.require((arm is None or binary["sha256"] == arm.get("binary_sha256"))
                     and os.access(binary["path"], os.X_OK), "resume frozen binary differs")
        builds[role] = ArmBuildResult([], Path(binary["path"]), binary["sha256"], proof, [])
        artifact_pins[role] = artifact
    pins = [_receipt_file_pin(item, "resume build pin")
            for item in gate._array(receipt.get("buildPins"), "resume build pins")]
    for pin in pins:
        bundle.file(pin)
    return builds, artifact_pins, pins


def _validate_empty_resume_builds(
    bundle: gate.Bundle, root: Path, receipt: Mapping[str, object], arms: Mapping[str, ArmPin],
    reference_contract: gate.JsonObject | None, *, git_query: gate.GitQuery | None,
) -> None:
    expected: gate.JsonObject = {
        "arms": dict(arms),
        "sourcePair": {"before": gate._object(receipt.get("source"), "resume source refs")["before"]},
        "endpointRefs": {"before": gate._object(receipt.get("contexts"), "resume context refs")["before"]},
    }
    if reference_contract is not None:
        expected["referenceParent"] = reference_contract
    verified = gate.validate_expected_builds(bundle, root, expected, git_query=git_query)
    for role, arm_id in (("baseline", gate.baseline_arm_id(expected)), ("candidate", "candidate")):
        proof, arm = verified[role], arms[arm_id]
        gate.require(proof.get("binarySha256") == arm["binary_sha256"]
                     and proof.get("sourceSnapshotSha256") == arm["source_snapshot_sha256"]
                     and proof.get("lockSha256") == arm["lock_sha256"],
                     "resume verified build identity differs")

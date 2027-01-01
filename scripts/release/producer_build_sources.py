from __future__ import annotations
import producer_files
import producer_resume_builds

import hashlib
from pathlib import Path
from typing import NamedTuple
from collections.abc import Mapping
import verify_html_performance_evidence as gate
import html_performance_reference as reference
from producer_limits import LOCAL_CAPACITY_BASELINE, REFERENCE_FACTOR, LOCAL_CAPACITY_THRESHOLD

from producer_files import encoded
from producer_input_types import FilePin, FixedEpochContextInput
from producer_plan_types import CapacityBinding
from producer_receipts import _receipt_file_pin
from producer_resume_plan import _resume_legacy_source_before


class BuildSourceInputs(NamedTuple):
    source_before: FilePin
    capacity_input: FilePin
    snapshot: FilePin
    source_records: gate.SourceRecords


class FreshReferenceInputs(NamedTuple):
    source_root: Path
    source_before: FilePin
    snapshot: FilePin
    materialization: FilePin


def create_fresh_reference_inputs(root: Path, output: Path, selected: reference.ActiveReference,
                                  controller_source: FilePin, *,
                                  git_query: gate.GitQuery | None) -> FreshReferenceInputs:
    from html_performance_source_materialization import create_selected_source_proof, materialize

    source_root = output.parent / f"{output.name}.reference-source"
    records = materialize(root, source_root, selected.source_head, git_query=git_query)
    controller_pin = {"path": controller_source["path"], "sha256": controller_source["sha256"]}
    proof = create_selected_source_proof(root, source_root, selected, controller_pin,
                                         git_query=git_query)
    materialization = producer_files.write(output / "reference-source-proof.json", proof)
    rows = [{"path": name, "sha256": checksum, "size": size}
            for name, (checksum, size) in sorted(records.items())]
    snapshot = producer_files.write(output / "reference-source-snapshot.json", {
        "records": rows, "digest": hashlib.sha256(encoded(rows)).hexdigest()})
    absolute_rows = [{"path": str(source_root / name), "sha256": checksum, "size": size}
                     for name, (checksum, size) in sorted(records.items())]
    source_before = producer_files.write(output / "reference-source-before.json", {
        "schema": "krr-native-build-source-inventory-v1",
        "sourceManifestSchema": "krr-native-build-source-manifest-v1",
        "root": str(source_root), "head": selected.source_head, "files": absolute_rows,
        "trackedPaths": [row["path"] for row in absolute_rows], "untrackedPaths": [],
        "missingTrackedPaths": [], "stableEndpoints": True})
    return FreshReferenceInputs(source_root, source_before, snapshot, materialization)


def resume_fresh_reference_inputs(root: Path, bundle: gate.Bundle, receipt: gate.JsonObject,
                                  selected: reference.ActiveReference, *,
                                  git_query: gate.GitQuery | None) -> FreshReferenceInputs:
    from html_performance_source_materialization import verify_selected_source_proof

    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    artifact = _receipt_file_pin(artifacts.get("baseline"), "resume reference build")
    build = bundle.json(artifact)
    gate.require(build.get("referenceRole") == "fresh-history-source", "resume reference role differs")
    materialization = _receipt_file_pin(build.get("selectedSourceProofRef"), "resume selected source proof")
    before = _receipt_file_pin(build.get("sourceBeforeRef"), "resume reference source before")
    snapshot = _receipt_file_pin(build.get("sourceSnapshotRef"), "resume reference snapshot")
    controller = _receipt_file_pin(build.get("controllerSourceBeforeRef"), "resume controller source before")
    for pin in (artifact, materialization, before, snapshot, controller):
        bundle.file(pin)
    proof = bundle.json(materialization)
    source_root = Path(gate._text(proof.get("materializedRoot"), "resume historical source root"))
    controller_pin = {"path": controller["path"], "sha256": controller["sha256"]}
    verify_selected_source_proof(root, source_root, selected, controller_pin, proof, git_query=git_query)
    return FreshReferenceInputs(source_root, before, snapshot, materialization)


def write_build_source_inputs(root: Path, output: Path, initial: gate.JsonObject,
                              binding: CapacityBinding, *, git_query: gate.GitQuery | None = None,
                              extra_capacity_inputs: Mapping[str, FilePin] | None = None,
                              fixed_resume: tuple[gate.Bundle, gate.JsonObject, FixedEpochContextInput] | None = None,
                              legacy_resume: tuple[gate.Bundle, gate.JsonObject] | None = None,
                              ) -> BuildSourceInputs:
    if fixed_resume is not None:
        resume_bundle, resume_receipt, origin = fixed_resume
        source_before, _ = producer_resume_builds._resume_fixed_source_pins(root, resume_bundle, resume_receipt, origin,
                                                     git_query=git_query)
        gate.require(resume_bundle.json(source_before) == initial, "fixed initial source differs")
    elif legacy_resume is not None:
        source_before = _resume_legacy_source_before(*legacy_resume, initial)
    else:
        source_before = producer_files.write(output / "source-before.json", initial)
    capacity_input_value: gate.JsonObject = {
        "sourceBeforeRef": source_before,
        "bindingRef": {"path": str(binding.document), "sha256": binding.document_sha256},
        "stateRef": {"path": str(binding.state), "sha256": binding.state_sha256},
        "protectedRegistryRef": {"path": str(binding.registry), "sha256": binding.registry_sha256},
        "protectedReferenceCount": len(binding.references), "target": str(root / "target"),
        "baselineBytes": LOCAL_CAPACITY_BASELINE, "factor": REFERENCE_FACTOR, "thresholdBytes": LOCAL_CAPACITY_THRESHOLD,
    }
    if extra_capacity_inputs is not None:
        capacity_input_value.update(extra_capacity_inputs)
    capacity_input = producer_files.write(output / "capacity-inputs.json", capacity_input_value)
    if fixed_resume is not None:
        resume_bundle, resume_receipt, origin = fixed_resume
        _, snapshot = producer_resume_builds._resume_fixed_source_pins(root, resume_bundle, resume_receipt, origin,
                                                git_query=git_query)
        source_records = gate.committed_records(root, origin["head"], git_query=git_query)
    else:
        snapshot_rows = [{**row, "path": str(Path(gate._text(row["path"], "source path")).relative_to(root))}
                         for row in gate._objects(initial["files"], "source files")]
        snapshot = producer_files.write(output / "shared-source-snapshot.json", {
            "records": snapshot_rows,
            "digest": hashlib.sha256(encoded(snapshot_rows)).hexdigest(),
        })
        source_records = gate.current_source(root, initial, git_query=git_query)
    return BuildSourceInputs(source_before, capacity_input, snapshot, source_records)

from __future__ import annotations
import measurement_command
import producer_capacity
import producer_files

import verify_html_performance_evidence as gate

from performance_production import PerformanceRun
from producer_build_sources import (
    BuildSourceInputs, create_fresh_reference_inputs, resume_fresh_reference_inputs,
    write_build_source_inputs,
)
from producer_capture import validate_interaction
from producer_input_types import FilePin
from producer_receipts import _receipt_file_pin
from producer_resume_builds import _resume_catalog_validation_pin
from producer_resume_plan import _resume_candidate_snapshot_pin, _resume_context_pin


def _admission(job: PerformanceRun) -> None:
    measurement_command._measurement_command(["just", "runtime-bundle-check"], cwd=job.root, role="preflight", log_directory=job.lifecycle)
    job.require_source_stable("source changed during runtime bundle check")
    if job.capacity_document is None or job.capacity_document_sha256 is None:
        raise ValueError("capacity binding input required before builds")
    job.binding = producer_capacity.load_capacity_binding(job.root, job.capacity_document, job.capacity_document_sha256)
    job.output.mkdir(parents=True)
    job.catalog_capture_validation_pin = None
    if job.catalog_capture_validation is not None:
        job.catalog_capture_validation_pin = producer_files.write(
            job.output / "catalog-chrome-capture-validation.json", job.catalog_capture_validation,
        )
        if job.resumed_receipt is not None and job.resumed_bundle is not None:
            job.catalog_capture_validation_pin = _resume_context_pin(
                job.resumed_bundle, job.resumed_receipt, job.catalog_capture_validation_pin,
                _resume_catalog_validation_pin(
                    job.resumed_bundle, job.resumed_receipt,
                    job.resume_batch.resolve() / "catalog-chrome-capture-validation.json"
                    if job.resume_batch is not None else None,
                ),
            )
    job.harness = job.root / gate.HARNESS_ROOT
    job.lock = job.harness / "Cargo.lock"
    gate.require(gate.sha256(job.lock) == gate.LOCK_SHA, "common lock pin differs")
    job.fixture = None
    job.dom = None
    job.plan = None
    job.plan_path = None
    job.plan_pin = None
    if job.catalog_conditions is None:
        job.fixture = job.root / "tests/fixtures/html/interaction-fidelity.html"
        job.dom = job.root / "tmp/html-interaction-suite/krr.json"
        state = gate.read_json(job.dom)
        validate_interaction(state, gate.sha256(job.fixture))
        job.plan = {"fixture_sha256": gate.sha256(job.fixture), "operation": "action-button-toggle", "x": 100.0, "y": 100.0, "expected_dom_state_path": str(job.dom), "expected_dom_state_sha256": gate.sha256(job.dom)}
        job.plan_path = job.output / "operation-plan.json"
        job.plan_pin = producer_files.write(job.plan_path, job.plan)
    extra_capacity_inputs: dict[str, FilePin] = {}
    if job.catalog_manifest_pin is not None:
        extra_capacity_inputs["catalogManifestRef"] = job.catalog_manifest_pin
    if job.catalog_plan_pin is not None:
        extra_capacity_inputs["catalogPlanRef"] = job.catalog_plan_pin
    fixed_resume = ((job.resumed_bundle, job.resumed_receipt, job.fixed_epoch)
                    if job.resumed_bundle is not None and job.resumed_receipt is not None
                    and job.fixed_epoch is not None else None)
    if job.fixed_epoch is not None and job.resumed_receipt is None:
        if job.origin_bundle is None or job.origin_artifact is None:
            raise ValueError("fixed epoch origin is missing")
        origin_proof = job.origin_bundle.json(job.origin_artifact)
        fixed_source = _receipt_file_pin(origin_proof.get("sourceBeforeRef"), "fixed source")
        fixed_snapshot = _receipt_file_pin(origin_proof.get("sourceSnapshotRef"), "fixed snapshot")
        fixed_capacity = _receipt_file_pin(origin_proof.get("capacityInputRef"), "fixed capacity input")
        for pin in (fixed_source, fixed_snapshot, fixed_capacity):
            job.origin_bundle.file(pin)
        job.build_inputs = BuildSourceInputs(
            fixed_source, fixed_capacity, fixed_snapshot,
            gate.committed_records(job.root, job.fixed_epoch["head"], git_query=job.git_query),
        )
    else:
        legacy_resume = ((job.resumed_bundle, job.resumed_receipt)
                         if job.resumed_bundle is not None and job.resumed_receipt is not None
                         and job.fixed_epoch is None else None)
        job.build_inputs = write_build_source_inputs(job.root, job.output, job.initial, job.binding,
            git_query=job.git_query, extra_capacity_inputs=extra_capacity_inputs,
            fixed_resume=fixed_resume, legacy_resume=legacy_resume)
    if job.fixed_epoch is None and job.resumed_receipt is not None and job.resumed_bundle is not None:
        job.build_inputs = job.build_inputs._replace(snapshot=_resume_context_pin(
            job.resumed_bundle, job.resumed_receipt, job.build_inputs.snapshot,
            _resume_candidate_snapshot_pin(job.resumed_bundle, job.resumed_receipt),
        ))
    job.fresh_inputs = None
    if job.fresh_reference is not None:
        job.fresh_inputs = (resume_fresh_reference_inputs(job.root, job.resumed_bundle, job.resumed_receipt,
                                                    job.fresh_reference, git_query=job.git_query)
                        if job.resumed_bundle is not None and job.resumed_receipt is not None else
                        create_fresh_reference_inputs(job.root, job.output, job.fresh_reference,
                                                      job.build_inputs.source_before, git_query=job.git_query))
    job.approved = producer_files.write(job.output / "approved-source.json", job.initial)
    job.head = gate._text(job.initial["head"], "source HEAD")
    job.inventory_digest = gate._text(job.initial["inventoryDigest"], "source inventory digest")
    job.target = job.root / "target"
    job.source_records = job.build_inputs.source_records

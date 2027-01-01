from __future__ import annotations
import producer_files

import re
from pathlib import Path
from typing import cast
import verify_html_performance_evidence as gate

from performance_production import PerformanceRun
from producer_batch import _row_condition_id, _select_batch_rows
from producer_input_types import FilePin, SizedFilePin
from producer_reference import expected_arm_pins
from producer_resume_plan import _resume_condition_plan
from producer_transport_plan import _condition_provenance, _preflight_condition_transport_refs


def _manifest(job: PerformanceRun) -> None:
    if job.catalog_conditions is None:
        assert job.fixture is not None and job.plan_path is not None and job.dom is not None and job.plan is not None and job.plan_pin is not None
        for width, height in gate.VIEWPORTS:
            job.measurement_rows.append({"fixture": job.fixture, "fixture_sha256": gate.sha256(job.fixture),
                "plan_path": job.plan_path, "plan": job.plan, "plan_pin": job.plan_pin,
                "dom": job.dom, "dom_sha256": gate.sha256(job.dom),
                "viewport": {"width": width, "height": height, "scale": 1},
                "folder_name": f"{width}x{height}", "catalog": False})
    else:
        for condition in job.catalog_conditions:
            label = re.sub(r"[^a-zA-Z0-9.-]+", "_", condition["condition_id"])
            condition_dir = job.output / "conditions" / label
            condition_dir.mkdir(parents=True)
            condition_plan_path = condition_dir / "operation-plan.json"
            condition_plan_pin = producer_files.write(condition_plan_path, condition["operation_plan"])
            job.measurement_rows.append({"fixture": condition["fixture"],
                "fixture_sha256": condition["fixture_sha256"],
                "plan_path": condition_plan_path, "plan": condition["operation_plan"],
                "plan_pin": condition_plan_pin, "dom": None, "dom_sha256": "",
                "viewport": condition["viewport"], "folder_name": label, "catalog": True,
                "condition_id": condition["condition_id"], "case_id": condition["case_id"],
                "state": condition["state"], "operation_kind": condition["operation_kind"],
                "target_selector": condition["target_selector"],
                "operation_evidence": condition["operation_evidence"],
                "capture": condition["capture"], "link_captures": condition["link_captures"],
                "chrome_capture": condition["chrome_capture"],
                "chrome_receipt": condition["chrome_receipt"],
                "font_identity_request": condition["font_identity_request"],
                "font_identity_response": condition["font_identity_response"],
                "font_identity_binary_path": condition["font_identity_binary_path"],
                "font_identity_binary_sha256": condition["font_identity_binary_sha256"]})
    if job.resumed_receipt is not None and job.resumed_bundle is not None:
        for row in job.measurement_rows:
            condition_id = _row_condition_id(row)
            old_path, old_plan, old_pin = _resume_condition_plan(
                job.resumed_bundle, job.resumed_receipt, condition_id,
                gate._object(row["plan"], "current condition plan"),
            )
            row["plan_path"], row["plan"], row["plan_pin"] = old_path, old_plan, old_pin
    job.all_measurement_rows = job.measurement_rows
    job.condition_transport_refs = _preflight_condition_transport_refs(job.all_measurement_rows, job.resumed_bundle)
    job.all_condition_ids = ([_row_condition_id(row) for row in job.all_measurement_rows]
                         if job.catalog_conditions is not None else [])
    gate.require(len(job.all_condition_ids) == len(set(job.all_condition_ids)),
                 "measurement condition ids are duplicated")
    if job.catalog_conditions is not None:
        job.measurement_rows = _select_batch_rows(job.all_measurement_rows, job.resumed_id_set, job.max_conditions, job.condition_ids)
        gate.require([_row_condition_id(row) for row in job.measurement_rows] == job.selected_ids,
                     "batch selection changed")
    font_probe_input_paths: list[Path] = []
    if job.catalog_conditions:
        first_catalog = job.catalog_conditions[0]
        font_probe_input_paths = [
            Path(first_catalog["font_identity_request"]["path"]),
            Path(first_catalog["font_identity_response"]["path"]),
            Path(first_catalog["font_identity_binary_path"]),
        ]
    provenance_input_paths = [
        Path(cast(str, ref["path"]))
        for row in job.all_measurement_rows if row["catalog"]
        for ref in _condition_provenance(row, job.resumed_bundle)
    ]
    job.input_paths = [*[cast(Path, row["fixture"]) for row in job.all_measurement_rows],
                   *[cast(Path, row["plan_path"]) for row in job.all_measurement_rows],
                   *[cast(Path, row["dom"]) for row in job.all_measurement_rows if row["dom"] is not None],
                   *[Path(cast(FilePin, row["operation_evidence"])["path"]) for row in job.all_measurement_rows if row["catalog"]],
                   *[Path(cast(FilePin, row["capture"])["path"]) for row in job.all_measurement_rows if row["catalog"]],
                   *[Path(pin["path"]) for row in job.all_measurement_rows if row["catalog"]
                     for pin in cast(list[FilePin], row["link_captures"])],
                   *[Path(cast(SizedFilePin, row["chrome_capture"])['path']) for row in job.all_measurement_rows if row["catalog"]],
                   *[Path(cast(SizedFilePin, row["chrome_receipt"])['path']) for row in job.all_measurement_rows if row["catalog"]],
                   *font_probe_input_paths,
                   *provenance_input_paths,
                   *([job.catalog_manifest_path] if job.catalog_manifest_path is not None else []),
                   *([Path(job.catalog_plan_pin["path"])] if job.catalog_plan_pin is not None else []),
                   *([Path(job.catalog_capture_validation_pin["path"])] if job.catalog_capture_validation_pin is not None else []),
                   *([Path(pin["path"]) for pin in (
                       job.catalog_binary_refs.proof_ref,
                       job.catalog_binary_refs.build_report_ref,
                       job.catalog_binary_refs.binary_ref,
                       job.catalog_binary_refs.current_build_report_ref,
                   )] if job.catalog_binary_refs is not None else []),
                   job.lock, Path(job.build_inputs.snapshot["path"]), *job.binaries.values(),
                   *[dict(job.reference_proof.transport_sources).get(pin["path"], Path(pin["path"]))
                     if job.reference_proof is not None else Path(pin["path"])
                     for pin in job.reference_transport_refs],
                   job.binding.document, job.binding.state, job.binding.registry, *job.capacity_configs,
                   *[Path(pin["path"]) for pin in job.build_pins]]
    job.input_paths = list(dict.fromkeys(job.input_paths))
    if job.resumed_bundle is not None and job.resumed_receipt is not None:
        context_refs = gate._object(job.resumed_receipt.get("contexts"), "resume context refs")
        old_context = job.resumed_bundle.json(context_refs["before"])
        job.input_paths = [
            Path(gate._text(item.get("path"), "resumed context input path"))
            for item in gate._objects(old_context.get("inputs"), "resumed context inputs")
        ]
    job.arms = expected_arm_pins(
        job.builds, job.build_inputs.snapshot["sha256"], job.build_artifact_refs,
        reference_parent=job.reference_proof, reference_contract=job.reference_contract,
        fresh_snapshot_sha256=job.fresh_inputs.snapshot["sha256"] if job.fresh_inputs is not None else None,
        fresh_lock_sha256=job.fresh_reference.build_pins["lockSha256"] if job.fresh_reference is not None else None,
    )

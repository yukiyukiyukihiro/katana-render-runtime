from __future__ import annotations

from pathlib import Path
from typing import cast
import verify_html_performance_evidence as gate

from performance_production import PerformanceRun
from producer_input_types import FilePin, SizedFilePin, Viewport
from producer_plan_types import ExpectedPerformance
from producer_transport_plan import _condition_provenance, _planned_transport_refs, _validate_planned_inputs


def _expectations(job: PerformanceRun) -> None:
    def planned_expected(row: gate.JsonObject) -> ExpectedPerformance:
        job.fixture = cast(Path, row["fixture"])
        job.plan_pin = cast(FilePin, gate._object(row["plan_pin"], "operation plan pin"))
        plan_data = gate._object(row["plan"], "operation plan")
        row_dom = row["dom"]
        dom_sha256 = gate._text(row["dom_sha256"], "DOM evidence SHA")
        row_viewport = gate._object(row["viewport"], "measurement viewport")
        width = gate._integer(row_viewport.get("width"), "viewport width")
        height = gate._integer(row_viewport.get("height"), "viewport height")
        operation_name = gate._text(plan_data.get("operation") if not row["catalog"]
                                    else plan_data.get("operationKind"), "operation name")
        fixture_sha256 = gate._text(row["fixture_sha256"], "fixture SHA")
        viewport_value: Viewport = {"width": width, "height": height,
                                    "scale": gate._integer(row_viewport.get("scale"), "viewport scale")}
        dom_ref: FilePin = ({"path": str(row_dom), "sha256": dom_sha256} if row_dom is not None
                           else cast(FilePin, row["operation_evidence"]))
        expected: ExpectedPerformance = {"fixture_sha256": fixture_sha256, "operation_plan_sha256": job.plan_pin["sha256"], "operation": operation_name, "expected_dom_state_sha256": dom_sha256, "viewport": viewport_value, "provenance": {"rustc": job.before_context["toolContext"]["rustc"], "cargo": job.before_context["toolContext"]["cargo"], "environment_sha256": job.environment_sha}, "arms": job.arms, "reportPins": [], "operationPlanRef": job.plan_pin, "domStateRef": dom_ref}
        if job.reference_contract is not None:
            expected["referenceParent"] = dict(job.reference_contract)
        if row["catalog"]:
            catalog_identity = {key: row[key] for key in ("condition_id", "case_id", "state", "operation_kind", "target_selector")}
            catalog_identity["fixture_path"] = str(job.fixture)
            expected["catalogCondition"] = {**catalog_identity, "viewport": viewport_value, "fixture_sha256": fixture_sha256}
            expected["operationEvidenceRef"] = cast(FilePin, row["operation_evidence"])
            expected["catalogManifestRef"] = cast(FilePin, job.catalog_manifest_pin)
            expected["catalogPlanRef"] = cast(FilePin, job.catalog_plan_pin)
            expected["chromeCaptureRef"] = cast(SizedFilePin, row["chrome_capture"])
            expected["chromeReceiptRef"] = cast(SizedFilePin, row["chrome_receipt"])
            expected["catalogCaptureValidationRef"] = cast(FilePin, job.catalog_capture_validation_pin)
            expected["fontIdentityRequestRef"] = cast(SizedFilePin, row["font_identity_request"])
            expected["fontIdentityResponseRef"] = cast(SizedFilePin, row["font_identity_response"])
            expected["fontIdentityProbeBinary"] = {
                "path": cast(str, row["font_identity_binary_path"]),
                "sha256": cast(str, row["font_identity_binary_sha256"]),
            }
            if job.catalog_binary_refs is None:
                raise ValueError("catalog binary proof refs are missing")
            expected["catalogBinaryProofRef"] = job.catalog_binary_refs.proof_ref
            expected["catalogBuildReportRef"] = job.catalog_binary_refs.build_report_ref
            expected["catalogCaptureBinaryRef"] = job.catalog_binary_refs.binary_ref
            expected["catalogCurrentBuildReportRef"] = job.catalog_binary_refs.current_build_report_ref
        return expected

    job.planned = {}
    planned_inputs: list[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                               list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]] = []
    for row in job.all_measurement_rows:
        expected = planned_expected(row)
        name = gate._text(row["folder_name"], "measurement folder")
        gate.require(name not in job.planned, "measurement folders are duplicated")
        job.planned[name] = expected
        provenance = _condition_provenance(row, job.resumed_bundle) if row["catalog"] else []
        planned_inputs.append((
            cast(gate.JsonObject, expected),
            cast(gate.JsonObject, job.build_inputs.snapshot),
            cast(gate.JsonObject, row["capture"]) if row["catalog"] else None,
            cast(list[gate.JsonObject], row["link_captures"]) if row["catalog"] else [],
            provenance,
            gate.planned_execution_inputs(job.root, cast(gate.JsonObject, expected), job.binary_refs),
        ))
    _validate_planned_inputs(cast(gate.JsonObject, job.before_context), planned_inputs)
    job.planned_transport_refs = _planned_transport_refs(
        planned_inputs, job.preflight_transport_refs, job.transport_bundles, job.reference_sources,
    )
    gate.require(job.planned_transport_refs == job.preflight_transport_refs,
                 "planned transport closure changed after preflight")
    job.transport_attempts = list(job.resumed_attempts)
    job.expected_all = []
    job.completed_rows = []
    job.checkpoint_pins = []
    job.worker_attempt_pins = []
    job.retention_transport_pins = []
    job.retention_diagnostics = []

from __future__ import annotations
import producer_files

from pathlib import Path
from typing import cast
from collections.abc import Mapping
import verify_html_performance_evidence as gate

from performance_production import PerformanceRun
from producer_input_types import ContextSnapshot, FilePin, SizedFilePin
from producer_pins import capacity_transport_refs
from producer_receipts import _receipt_file_pin


def _transport(job: PerformanceRun) -> None:
    if job.fixed_epoch is None:
        job.source_end = producer_files.write(job.output / "source-end.json", cast(ContextSnapshot, job.after_context)["source"])
    elif job.resumed_bundle is not None and job.resumed_receipt is not None:
        job.source_end = _receipt_file_pin(gate._object(job.resumed_receipt["source"], "resume source")["end"],
                                       "fixed epoch source end")
        if job.resumed_attempts:
            previous_expected = job.resumed_bundle.json(job.resumed_attempts[0]["expected"])
            previous_pair = gate._object(previous_expected["sourcePair"], "resumed source pair")
            gate.require(previous_pair.get("schema") == "krr-html-performance-source-epoch-v3"
                         and previous_pair.get("epochContextRef") == job.fixed_context_pin,
                         "fixed epoch cannot reuse legacy or mismatched attempts")
            job.fixed_pair = gate._object(previous_pair["epochSourcePair"], "fixed epoch source pair")
            gate.require(job.fixed_pair.get("end") == job.source_end, "fixed epoch source end differs")
        else:
            if job.origin_bundle is None or job.origin_artifact is None:
                raise ValueError("fixed epoch origin is missing")
            origin_proof = job.origin_bundle.json(job.origin_artifact)
            original_capacity = _receipt_file_pin(origin_proof.get("capacityInputRef"), "fixed capacity input")
            job.fixed_pair = {"before": job.build_inputs.source_before, "end": job.source_end,
                          "approvedSourceRef": job.build_inputs.source_before,
                          "inputPins": [job.build_inputs.source_before, original_capacity],
                          "approvedInventoryDigest": job.inventory_digest, "snapshot": job.build_inputs.snapshot}
    else:
        if job.fixed_source_end is None:
            raise ValueError("fixed epoch source end is missing")
        job.source_end = job.fixed_source_end
        job.fixed_pair = {"before": job.build_inputs.source_before, "end": job.source_end,
                      "approvedSourceRef": job.build_inputs.source_before,
                      "inputPins": [job.build_inputs.source_before, job.build_inputs.capacity_input],
                      "approvedInventoryDigest": job.inventory_digest, "snapshot": job.build_inputs.snapshot}
    mapping = {"sourceBeforeEqualsEnd": "source", "inputsBeforeEqualsEnd": "inputs", "registryBeforeEqualsEnd": "registry", "cacheBeforeEqualsEnd": "cache", "cacheUnionBeforeEqualsEnd": "cacheUnion", "cacheUnionScopeRestored": "scope", "configBeforeEqualsEnd": "config", "preferenceBeforeEqualsEnd": "preference", "toolContextBeforeEqualsEnd": "toolContext"}
    if job.fixed_epoch is not None:
        mapping["sourceBeforeEqualsEnd"] = "liveCheckout"
    before_endpoint: Mapping[str, object] = job.before_context
    after_endpoint: Mapping[str, object] = job.after_context
    job.flags = {name: before_endpoint[key] == after_endpoint[key] for name, key in mapping.items()}
    job.refs = [job.build_inputs.source_before, job.source_end, job.approved, job.build_inputs.snapshot,
                           job.before_pin, job.end_pin, job.build_inputs.capacity_input, *job.build_pins,
                           *job.planned_transport_refs,
                           *[FilePin(path=str(p), sha256=gate.sha256(p)) for p in job.binaries.values()],
                           *job.checkpoint_pins, *job.worker_attempt_pins, *job.retention_transport_pins,
                           *capacity_transport_refs(job.binding)]
    if job.fixed_context_pin is not None:
        job.refs.append(job.fixed_context_pin)
    job.refs.extend(job.reference_transport_refs)
    job.checkout_sources = []
    if job.resumed_bundle is not None:
        job.refs.extend(
            FilePin(path=gate._text(item.get("originalPath"), "resumed bundle path"),
                    sha256=gate._text(item.get("sha256"), "resumed bundle SHA"))
            for item in gate._objects(job.resumed_bundle.manifest.get("files"), "resumed bundle files")
        )
    if job.origin_bundle is not None and job.fixed_epoch is not None:
        job.refs.append({"path": str(job.fixed_epoch["directory"] / "bundle.json"),
                     "sha256": job.fixed_epoch["manifest_sha256"]})
        job.refs.extend(
            FilePin(path=gate._text(item.get("originalPath"), "origin bundle path"),
                    sha256=gate._text(item.get("sha256"), "origin bundle SHA"))
            for item in gate._objects(job.origin_bundle.manifest.get("files"), "origin bundle files")
        )
        job.checkout_sources = [(job.program_head, job.program_records)]
        for endpoint in (job.before_context, job.after_context):
            live = gate._object(endpoint.get("liveCheckout"), "live checkout")
            job.checkout_sources.append((gate._text(live.get("head"), "live program HEAD"),
                                     gate._v3_live_programs(job.root, live)))
    for row in job.all_measurement_rows:
        job.refs.append(FilePin(path=str(row["plan_path"]), sha256=gate.sha256(cast(Path, row["plan_path"]))))
        if row["dom"] is not None:
            job.refs.append(FilePin(path=str(row["dom"]), sha256=gate.sha256(cast(Path, row["dom"]))))
        if row["catalog"]:
            operation_evidence_pin = cast(FilePin, row["operation_evidence"])
            capture = cast(FilePin, row["capture"])
            job.refs.extend([operation_evidence_pin, capture,
                         cast(SizedFilePin, row["chrome_capture"]),
                         cast(SizedFilePin, row["chrome_receipt"]),
                         cast(SizedFilePin, row["font_identity_request"]),
                         cast(SizedFilePin, row["font_identity_response"]),
                         *cast(list[FilePin], row["link_captures"])])
    if job.catalog_manifest_path is not None and job.catalog_manifest_pin is not None:
        job.refs.append(job.catalog_manifest_pin)
    if job.catalog_plan_pin is not None:
        job.refs.append(job.catalog_plan_pin)
    if job.catalog_capture_validation_pin is not None:
        job.refs.append(job.catalog_capture_validation_pin)
    if job.catalog_binary_refs is not None:
        job.refs.extend((job.catalog_binary_refs.proof_ref,
                     job.catalog_binary_refs.build_report_ref,
                     job.catalog_binary_refs.binary_ref,
                     job.catalog_binary_refs.current_build_report_ref))

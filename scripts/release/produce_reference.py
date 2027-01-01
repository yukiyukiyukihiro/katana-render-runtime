from __future__ import annotations
import measurement_command
import producer_capture
import producer_context
import producer_reference
import producer_source

from pathlib import Path
from typing import cast
import verify_html_performance_evidence as gate
import html_performance_reference as reference

from performance_production import PerformanceRun
from producer_files import _validate_planned_executable
from producer_input_types import FilePin
from producer_pins import _pinned_json


def _reference(job: PerformanceRun) -> None:
    if job.fixed_epoch is None:
        job.initial = producer_source.source(job.root, git_query=job.git_query)
        initial_live: gate.JsonObject | None = None
    else:
        if job.origin_bundle is None or job.origin_artifact is None:
            raise ValueError("fixed epoch origin is missing")
        origin_proof = job.origin_bundle.json(job.origin_artifact)
        job.initial = job.origin_bundle.json(origin_proof["sourceBeforeRef"])
        if job.resumed_receipt is None:
            source_ends = [
                {"path": gate._text(item.get("originalPath"), "origin source end path"),
                 "sha256": gate._text(item.get("sha256"), "origin source end SHA")}
                for item in gate._objects(job.origin_bundle.manifest.get("files"), "origin files")
                if gate._text(item.get("originalPath"), "origin path").endswith("/source-end.json")
            ]
            gate.require(len(source_ends) == 1, "fixed epoch source end is missing or ambiguous")
            job.fixed_source_end = cast(FilePin, source_ends[0])
            end_source = job.origin_bundle.json(job.fixed_source_end)
            gate.require(all(job.initial.get(key) == end_source.get(key) for key in gate.SOURCE_KEYS)
                         and end_source.get("stableEndpoints") is True,
                         "fixed epoch original source endpoints differ")
        initial_live = producer_context._live_checkout(job.root, job.lifecycle)
        if job.resumed_receipt is not None and job.resumed_bundle is not None:
            epoch_context = gate._object(job.resumed_receipt.get("epochContextRef"), "resume epoch context")
            resumed_program_context = job.resumed_bundle.json(epoch_context)
            gate._v3_program_source(job.root, resumed_program_context, [{"liveCheckout": initial_live}],
                                    git_query=job.git_query, memory_policy_version="html-memory-v4")
    def require_source_stable(message: str) -> None:
        if job.fixed_epoch is None:
            gate.require(producer_source.source(job.root, git_query=job.git_query) == job.initial, message)
        else:
            gate.require(producer_context._live_checkout(job.root, job.lifecycle) == initial_live, message)
    job.reference_proof = None
    job.reference_contract = None
    job.reference_wrapper_pin = None
    job.reference_transport_refs = []
    job.fresh_reference = None
    job.catalog_capture_validation = None
    if job.catalog_conditions is not None:
        if (job.catalog_manifest_pin is None or job.catalog_plan_pin is None
                or job.catalog_binary_refs is None):
            raise ValueError("catalog capture validation pins are missing")
        validation = measurement_command._measurement_command(
            ["bun", "run", "scripts/html/fidelity-acceptance-cli.ts",
             "catalog-stage90-validate-captures", job.catalog_manifest_pin["path"],
             job.catalog_plan_pin["path"]],
            cwd=job.root, role="preflight", log_directory=job.lifecycle,
        )
        job.catalog_capture_validation = producer_capture._validate_catalog_capture_envelope(
            validation.stdout, job.catalog_manifest_pin, job.catalog_plan_pin, job.catalog_conditions,
        )
        gate._require_html84_acceptance(
            job.catalog_capture_validation, diagnostic=job._allow_catalog_diagnostic,
        )
        require_source_stable("source changed during strict Chrome capture validation")
    if job.reference_parent_wrapper is not None and job.reference_parent_wrapper_sha256 is not None:
        (job.reference_proof, job.reference_contract, job.reference_wrapper_pin,
         job.reference_transport_refs) = producer_reference.load_reference_parent(
            job.root, job.reference_parent_wrapper, job.reference_parent_wrapper_sha256,
            git_query=job.git_query,
        )
        _validate_planned_executable(
            _pinned_json(Path(job.reference_wrapper_pin["path"]), job.reference_wrapper_pin["sha256"]),
            {"path": str(job.reference_proof.frozen_binary_path), "sha256": job.reference_proof.binary_sha256},
            reference_proof=job.reference_proof,
        )
    elif job.catalog_conditions is not None and not job._allow_catalog_diagnostic:
        def reference_query(path: Path, args: tuple[str, ...]) -> str:
            return gate.git(path, *args, git_query=job.git_query)
        selected = reference.active_reference_at_commit(
            job.root, gate._text(job.initial["head"], "source HEAD"), reference_query,
            allow_legacy_missing=True,
        )
        if selected is None:
            raise ValueError("active performance reference is required")
        job.fresh_reference = selected
        role = "fresh-history-source-" + selected.record_id
        job.reference_contract = {"role": role, "armId": role,
                              "referenceKind": "fresh-history-source", "recordId": selected.record_id,
                              "originalArm": "candidate", "publishedSdk": False,
                              "parentHead": selected.source_head}
    job.require_source_stable = require_source_stable

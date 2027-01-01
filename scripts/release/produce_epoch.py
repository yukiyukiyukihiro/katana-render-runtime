from __future__ import annotations
import producer_context
import producer_files

from pathlib import Path
from typing import cast
import verify_html_performance_evidence as gate

from performance_production import PerformanceRun
from producer_epoch_resume import _validate_resume_batch
from producer_files import _validate_planned_executable
from producer_pins import _pinned_json
from producer_receipts import _receipt_file_pin
from producer_resume_builds import _validate_empty_resume_builds
from producer_resume_roles import _validate_resume_worker_roles
from producer_transport_plan import _preflight_planned_transport


def _epoch(job: PerformanceRun) -> None:
    job.binary_refs = {
        role: {"path": str(build.binary), "sha256": build.binary_sha256}
        for role, build in job.builds.items()
    }
    for role, artifact in job.build_artifact_refs.items():
        proof = _pinned_json(Path(artifact["path"]), artifact["sha256"])
        _validate_planned_executable(proof, job.binary_refs[role],
                                     reference_proof=job.reference_proof if role == "baseline" else None)
    if job.fixed_epoch is not None and job.resumed_bundle is not None and job.resumed_receipt is not None:
        previous_contexts = gate._object(job.resumed_receipt.get("contexts"), "resume context refs")
        previous_context = job.resumed_bundle.json(previous_contexts["before"])
        for attempt in job.resumed_attempts:
            _validate_resume_worker_roles(job.resumed_bundle, job.resumed_receipt,
                                          job.resumed_bundle.json(attempt["expected"]), job.arms,
                                          previous_context, job.reference_proof)
    catalog_refs: dict[str, object] = {}
    if job.catalog_conditions is not None:
        if job.catalog_binary_refs is None:
            raise ValueError("catalog binary proof refs are missing")
        catalog_refs = {"catalogManifestRef": job.catalog_manifest_pin, "catalogPlanRef": job.catalog_plan_pin,
                        "catalogCaptureValidationRef": job.catalog_capture_validation_pin,
                        "catalogBinaryProofRef": job.catalog_binary_refs.proof_ref,
                        "catalogBuildReportRef": job.catalog_binary_refs.build_report_ref,
                        "catalogCaptureBinaryRef": job.catalog_binary_refs.binary_ref,
                        "catalogCurrentBuildReportRef": job.catalog_binary_refs.current_build_report_ref}
    job.transport_bundles = [bundle for bundle in (job.resumed_bundle, job.origin_bundle) if bundle is not None]
    job.reference_sources = dict(job.reference_proof.transport_sources) if job.reference_proof is not None else {}
    job.preflight_transport_refs = _preflight_planned_transport(
        job.root, job.all_measurement_rows, cast(gate.JsonObject, job.build_inputs.snapshot), job.arms, job.binary_refs,
        job.reference_contract, catalog_refs, job.condition_transport_refs,
        job.transport_bundles, job.reference_sources, job.resumed_bundle,
    )
    if job.resumed_bundle is not None and job.resumed_receipt is not None and not job.resumed_attempts:
        if job.fixed_epoch is None:
            _validate_empty_resume_builds(job.resumed_bundle, job.root, job.resumed_receipt, job.arms,
                                          job.reference_contract, git_query=job.git_query)
        else:
            gate.require(job.reference_proof is not None and job.reference_wrapper_pin is not None,
                         "empty fixed epoch requires verified historical baseline")
            artifacts = gate._object(job.resumed_receipt.get("buildArtifacts"), "empty epoch artifacts")
            gate.require(artifacts.get("baseline") == job.reference_wrapper_pin
                         and artifacts.get("candidate") == job.origin_artifact,
                         "empty epoch build roles differ")
    job.before_context = (producer_context.context(job.root, job.target, job.input_paths, job.lifecycle, git_query=job.git_query)
                      if job.fixed_epoch is None else
                      producer_context.context(job.root, job.target, job.input_paths, job.lifecycle, git_query=job.git_query,
                              epoch_origin=job.fixed_epoch))
    job.fixed_context_pin = None
    job.fixed_pair = None
    job.program_records = {}
    if job.fixed_epoch is not None:
        if job.origin_bundle is None:
            raise ValueError("fixed epoch origin is missing")
        checkout = gate._object(job.before_context.get("liveCheckout"), "live checkout")
        if job.resumed_receipt is None:
            program_source = checkout
            fixed_context: gate.JsonObject = {
                "schema": "krr-html-performance-fixed-epoch-context-v1", "source": job.initial,
                "inputs": job.before_context["inputs"], "toolContext": job.before_context["toolContext"],
                "programSource": program_source,
                "measurementCapacityBindingRef": {"path": str(job.binding.document),
                                                   "sha256": job.binding.document_sha256},
            }
        else:
            if job.resumed_bundle is None:
                raise ValueError("resume epoch bundle is missing")
            job.fixed_context_pin = _receipt_file_pin(job.resumed_receipt.get("epochContextRef"), "resume epoch context")
            fixed_context = job.resumed_bundle.json(job.fixed_context_pin)
            program_source = gate._object(fixed_context.get("programSource"), "resume program source")
            if "measurementCapacityBindingRef" in fixed_context:
                gate.require(fixed_context["measurementCapacityBindingRef"] == {
                    "path": str(job.binding.document), "sha256": job.binding.document_sha256,
                }, "resume measurement capacity binding differs")
        job.program_head = gate._text(program_source.get("head"), "program source HEAD")
        job.program_records = gate._v3_program_source(job.root, fixed_context, [dict(job.before_context)],
                                                  git_query=job.git_query, memory_policy_version="html-memory-v4")
        from html_performance_source_reuse import _modes
        tree = gate._git_output(job.root, ("ls-tree", "-r", "-z", job.program_head), git_query=job.git_query)
        if not isinstance(tree, bytes):
            raise ValueError("program source Git tree is not binary")
        modes = _modes(tree)
        for name in job.program_records:
            mode = (job.root / name).stat().st_mode
            gate.require(modes.get(name) == ("100755" if mode & 0o111 else "100644"),
                         "measurement program mode differs")
        if job.resumed_receipt is None:
            job.fixed_context_pin = producer_files.write(job.output / "fixed-epoch-context.json", fixed_context)
    job.before_pin = producer_files.write(job.output / "context-before.json", job.before_context)
    job.environment_sha = job.before_pin["sha256"]
    if job.resumed_receipt is not None and job.resumed_bundle is not None:
        # 前回の終端と今回の開始が違う場合は、重い測定より先に拒否する。
        _validate_resume_batch(
            job.resumed_receipt, job.resumed_bundle, job.resumed_attempts, head=job.head, source=job.initial,
            before_context=job.before_context, after_context=job.before_context, arms=job.arms,
            epoch_root=job.root if job.fixed_epoch is not None else None,
            epoch_log_directory=job.lifecycle if job.fixed_epoch is not None else None,
            reference_proof=job.reference_proof,
            git_query=job.git_query,
        )

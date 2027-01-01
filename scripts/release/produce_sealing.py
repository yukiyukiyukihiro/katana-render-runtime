from __future__ import annotations
import producer_receipts
import producer_resume_plan

import json
import verify_html_performance_evidence as gate
import html_performance_memory_policy as memory_policy

from measurement_limits import _batch_policy_accepted
from performance_production import PerformanceRun
from producer_batch import _batch_formal_acceptance, _finalize_with_failure_receipt
from producer_input_types import FilePin
from producer_receipts import write_batch_receipt
from producer_resume_plan import _completed_batch_ids
from producer_seal import _verify_and_seal_catalog_batch, write_formal_verification_receipt


def _sealing(job: PerformanceRun) -> None:
    seal_started = False

    def seal_failed_receipt() -> FilePin:
        nonlocal seal_started
        seal_started = True
        failed_bundle = gate.Bundle(job.bundle)
        failed_ids = [producer_receipts._attempt_condition_id(failed_bundle, attempt) for attempt in job.transport_attempts]
        gate.require(len(failed_ids) == len(set(failed_ids)),
                     "batch attempts contain duplicate conditions")
        return write_batch_receipt(
            job.output, head=job.head, source_before=job.build_inputs.source_before,
            source_end=job.source_end, context_before=job.before_pin, context_end=job.end_pin,
            build_artifacts=job.build_artifact_refs, build_pins=job.build_pins,
            condition_ids=failed_ids, complete_condition_ids=(), policy_accepted=False,
            attempts=job.transport_attempts, bundle=job.bundle,
            catalog_validation=job.catalog_capture_validation_pin, epoch_context=job.fixed_context_pin,
        )

    def failure_seal_if_needed() -> None:
        if not seal_started:
            seal_failed_receipt()

    def finalize() -> gate.JsonObject:
        current_bundle = gate.Bundle(job.bundle)
        attempt_ids = [producer_receipts._attempt_condition_id(current_bundle, attempt)
                       for attempt in job.transport_attempts]
        gate.require(len(attempt_ids) == len(set(attempt_ids)),
                     "batch attempts contain duplicate conditions")
        accepted_ids = set(_completed_batch_ids(
            job.resumed_accepted_ids, job.measurement_rows, job.completed_rows, job.expected_all,
        ))
        gate.require(accepted_ids <= set(attempt_ids), "batch complete conditions are missing from attempts")
        complete_ids = [condition_id for condition_id in attempt_ids if condition_id in accepted_ids]
        comparison_results = []
        reassessments: list[gate.JsonObject] = []
        for attempt in job.transport_attempts:
            result = current_bundle.json(gate._object(attempt["result"], "attempt result reference"))
            attempt_expected = current_bundle.json(gate._object(attempt["expected"], "attempt expected reference"))
            if "memoryPolicy" in result:
                paths = [current_bundle.file(pin) for pin in gate._objects(attempt_expected["reportPins"], "report pins")]
                evaluated: list[gate.JsonObject] = []
                gate._require_v2_memory_policy(
                    current_bundle, attempt_expected, result, paths,
                    non_comparable=result.get("comparisonStatus") == "nonComparable",
                    policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION, policy_sink=evaluated,
                    assessment_sink=reassessments, allow_rejected=True,
                )
                gate.require(len(evaluated) == 1, "memory policy evaluation is missing")
                result = {**result, "memoryPolicy": evaluated[0]}
            comparison_results.append(result)
        policy_accepted = _batch_policy_accepted(job.batch_failure, comparison_results, True)
        paired_conditions = sum(
            result.get("comparisonStatus") == "paired" for result in comparison_results
        )
        non_comparable_conditions = sum(
            result.get("comparisonStatus") == "nonComparable" for result in comparison_results
        )
        summary: gate.JsonObject = {
            "head": job.head, "bundle": str(job.bundle), "checks": len(job.transport_attempts) * 20,
            "completeConditions": len(complete_ids), "conditions": len(attempt_ids),
            "candidateConditions": paired_conditions + non_comparable_conditions,
            "pairedConditions": paired_conditions,
            "nonComparableConditions": non_comparable_conditions,
            "formalAccepted": job.fixed_epoch is None and _batch_formal_acceptance(
                attempt_ids, complete_ids, policy_accepted,
            ),
            "phaseRecords": producer_resume_plan._saved_phase_record_count(comparison_results),
            "batchFailure": type(job.batch_failure).__name__ if job.batch_failure else None,
            "memoryPolicyVersion": memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
            "memoryPolicyAssessments": reassessments,
        }
        if job.retention_diagnostics:
            summary["retentionDiagnostics"] = job.retention_diagnostics
        if job.catalog_manifest_path is not None:
            def seal_batch_receipt(*, failed: bool = False) -> FilePin:
                nonlocal seal_started
                seal_started = True
                return write_batch_receipt(
                    job.output, head=job.head, source_before=job.build_inputs.source_before,
                    source_end=job.source_end, context_before=job.before_pin, context_end=job.end_pin,
                    build_artifacts=job.build_artifact_refs, build_pins=job.build_pins,
                    condition_ids=attempt_ids, complete_condition_ids=() if failed else complete_ids,
                    policy_accepted=False if failed else policy_accepted,
                    attempts=job.transport_attempts, bundle=job.bundle,
                    catalog_validation=job.catalog_capture_validation_pin,
                    epoch_context=job.fixed_context_pin,
                )
            verified_result = _verify_and_seal_catalog_batch(
                job.bundle, job.root, job.transport_attempts, complete_ids,
                formal_ready=job.fixed_epoch is None and _batch_formal_acceptance(
                    attempt_ids, complete_ids, policy_accepted,
                ),
                diagnostic=job._allow_catalog_diagnostic,
                batch_failure=job.batch_failure,
                seal=seal_batch_receipt,
                failure_seal=seal_failed_receipt,
                summary=summary,
                git_query=job.git_query,
                epoch_origin=job.fixed_epoch,
            )
            if verified_result is not None and not job._allow_catalog_diagnostic:
                write_formal_verification_receipt(job.bundle, job.head, verified_result)
        return summary

    summary = _finalize_with_failure_receipt(
        finalize, failure_seal_if_needed if job.catalog_manifest_path is not None else None,
    )
    if job.catalog_manifest_path is None:
        gate._verify_legacy_diagnostic(job.bundle, job.root, git_query=job.git_query)
    print(json.dumps(summary))
    if job.batch_failure is not None:
        raise job.batch_failure

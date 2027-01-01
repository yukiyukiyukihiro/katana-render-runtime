from __future__ import annotations
import measurement_limits
import producer_context
import producer_files
import producer_worker_pairs

import json
import platform
import sys
from pathlib import Path
from typing import cast
import verify_html_performance_evidence as gate
import html_performance_memory_policy as memory_policy

from measurement_limits import BatchBudgetExhausted
from performance_production import PerformanceRun
from producer_capture import write_condition_checkpoint
from producer_condition_policy import _condition_measurement_policy, _condition_result
from producer_environment import _performance_worker_environment
from producer_epoch_resume import _validate_resume_batch
from producer_pins import _catalog_pair_manifest_fields
from worker_attempt_streams import _worker_attempt_pins_in


def _execution(job: PerformanceRun) -> None:
    for row in job.measurement_rows:
        try:
            measurement_limits._require_batch_budget(job.batch_deadline)
        except BatchBudgetExhausted as error:
            job.batch_failure = error
            break
        job.fixture = cast(Path, row["fixture"])
        job.plan_path = cast(Path, row["plan_path"])
        plan_data = gate._object(row["plan"], "operation plan")
        row_viewport = gate._object(row["viewport"], "measurement viewport")
        width = gate._integer(row_viewport.get("width"), "viewport width")
        height = gate._integer(row_viewport.get("height"), "viewport height")
        folder = job.output / gate._text(row["folder_name"], "measurement folder")
        folder.mkdir()
        expected = job.planned[gate._text(row["folder_name"], "measurement folder")]
        viewport_value = expected["viewport"]
        try:
            collection = producer_worker_pairs._collect_condition_worker_pairs(
                folder=folder, row=row, expected=expected, fixture=job.fixture,
                plan_path=job.plan_path, width=width, height=height, viewport=viewport_value,
                builds=job.builds, binaries=job.binaries, arms=job.arms, root=job.root, lifecycle=job.lifecycle,
                lock=job.lock, snapshot=job.build_inputs.snapshot, environment_sha=job.environment_sha,
                batch_deadline=job.batch_deadline,
                capture_runtime_execution=job.fixed_epoch is not None,
            )
        except BatchBudgetExhausted as error:
            job.worker_attempt_pins.extend(_worker_attempt_pins_in(folder))
            job.batch_failure = error
            break
        except BaseException as error:
            if not job.batch_mode:
                raise
            job.worker_attempt_pins.extend(_worker_attempt_pins_in(folder))
            job.batch_failure = error
            break
        order = collection.order
        reports = collection.reports
        condition_failures = collection.failures
        job.worker_attempt_pins.extend(collection.worker_attempt_pins)
        expected["reportPins"].extend(collection.report_pins)
        actual_phase_records = collection.actual_phase_records
        measurement_policy = _condition_measurement_policy(
            reports, expected, condition_failures, actual_phase_records,
        )
        manifest_data: gate.JsonObject = {"measurement_executed": True, "input_sha256": expected["fixture_sha256"], "environment_sha256": job.environment_sha, "platform": platform.platform(), "order": order}
        if row["catalog"]:
            manifest_data.update(_catalog_pair_manifest_fields(
                plan_data, row["condition_id"], row["operation_evidence"]))
        if condition_failures:
            manifest_data.update({"measurement_status": measurement_policy["status"],
                                  "failures": condition_failures})
        manifest_pin = producer_files.write(folder / "reports/pair-manifest.json", manifest_data)
        result = _condition_result(measurement_policy)
        if row["catalog"]:
            result["catalogCondition"] = expected["catalogCondition"]
            import html_performance_memory_evidence as memory_evidence
            import html_performance_retention_collection as retention_collection

            worker_environment = _performance_worker_environment(
                expected["provenance"]["rustc"], expected["provenance"]["cargo"],
                job.environment_sha, job.lock, job.build_inputs.snapshot,
            )
            try:
                measurement_limits._require_batch_budget(job.batch_deadline)
                retention_pin, retention_refs = retention_collection.collect(
                    folder, cast(gate.JsonObject, expected), binary=job.binaries["candidate"],
                    fixture=job.fixture, plan=job.plan_path, root=job.root, environment=worker_environment,
                )
                expected["memoryRetentionRef"] = retention_pin
                job.retention_transport_pins.extend(retention_refs)
                result["memoryPolicy"] = memory_evidence.evaluate_retention_record(
                    reports, cast(gate.JsonObject, expected), result,
                    policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
                )
            except BaseException as error:
                if not job.batch_mode:
                    raise
                job.batch_failure = error
                break
        job.checkpoint_pins.append(write_condition_checkpoint(folder, expected, result, manifest_data))
        job.expected_all.append((folder, expected, result, manifest_pin))
        job.completed_rows.append(row)
        if row["catalog"] and retention_collection.needs_diagnostic(result):
            diagnostic = retention_collection.diagnose(
                folder, cast(gate.JsonObject, expected), binary=job.binaries["candidate"],
                fixture=job.fixture, plan=job.plan_path, root=job.root, environment=worker_environment,
            )
            job.retention_diagnostics.append(diagnostic)
            print(json.dumps({"retentionDiagnostic": diagnostic}), file=sys.stderr, flush=True)
    job.after_context = (producer_context.context(job.root, job.target, job.input_paths, job.lifecycle, git_query=job.git_query)
                     if job.fixed_epoch is None else
                     producer_context.context(job.root, job.target, job.input_paths, job.lifecycle, git_query=job.git_query,
                             epoch_origin=job.fixed_epoch))
    if job.resumed_receipt is not None and job.resumed_bundle is not None:
        _validate_resume_batch(
            job.resumed_receipt, job.resumed_bundle, job.resumed_attempts, head=job.head, source=job.initial,
            before_context=job.before_context, after_context=job.after_context, arms=job.arms,
            epoch_root=job.root if job.fixed_epoch is not None else None,
            epoch_log_directory=job.lifecycle if job.fixed_epoch is not None else None,
            reference_proof=job.reference_proof,
            git_query=job.git_query,
        )
    job.end_pin = producer_files.write(job.output / "context-end.json", job.after_context)

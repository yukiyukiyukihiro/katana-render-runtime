from __future__ import annotations
import producer_batch
import producer_catalog
import producer_receipts
import producer_resume
import producer_resume_roles
import producer_source

import os
import platform
import time
from typing import cast
import verify_html_performance_evidence as gate
import html_performance_memory_policy as memory_policy
import html_performance_host_load_validation as load_validation
import html_performance_remote_evidence as remote_evidence

from performance_production import PerformanceRun
from producer_batch import (
    _batch_mode, _checked_requested_ids, _row_condition_id,
    _select_batch_rows,
)
from producer_input_types import FilePin


def _request(job: PerformanceRun) -> None:
    if job.catalog_manifest_path is None and not job._allow_legacy_diagnostic:
        raise ValueError("catalog capture manifest required for formal performance production")
    gate.require(job.condition_ids is None or job.catalog_manifest_path is not None,
                 "condition ids require a catalog")
    _checked_requested_ids(job.condition_ids, job.max_conditions)
    gate.require(platform.system() == "Darwin" and platform.machine() == "arm64", "measurement lane requires macOS Apple Silicon")
    gate.require(not job.output.exists() and job.output.is_relative_to(job.root / "tmp"), "fresh ignored owned output required")
    load_validation.require_current_cpu_observer_sources(job.root)
    if job.max_conditions is not None:
        gate.require(job.catalog_manifest_path is not None and 0 < job.max_conditions <= 84,
                     "batch max conditions requires a catalog and is between 1 and 84")
    gate.require(job.resume_batch is None or job.catalog_manifest_path is not None,
                 "batch resume requires a catalog")
    gate.require(job.fixed_epoch is None or job.resume_batch is not None
                 or job.reference_parent_wrapper is not None,
                 "new fixed epoch requires a verified baseline wrapper")
    gate.require((job.reference_parent_wrapper is None) == (job.reference_parent_wrapper_sha256 is None),
                 "reference parent wrapper requires its SHA256")
    gate.require(job.reference_parent_wrapper is None or job.catalog_manifest_path is not None,
                 "reference parent wrapper requires a catalog")
    job.batch_mode = _batch_mode(job.catalog_manifest_path, job.max_conditions, job.resume_batch)
    job.batch_failure = None
    job.resumed_receipt = None
    job.resumed_bundle = None
    job.resumed_attempts = []
    job.resumed_accepted_ids = []
    job.lifecycle = job.output.parent / f"{job.output.name}.lifecycle"
    gate.require(not job.lifecycle.exists(), "fresh measurement lifecycle output required")
    job.git_query = producer_source._make_git_query(job.lifecycle, scratch_root=job.root / "tmp")
    if job.resume_batch is not None:
        job.resumed_receipt, job.resumed_bundle, job.resumed_attempts = producer_resume.load_closed_batch(
            job.resume_batch.resolve(), job.root, fixed_epoch=job.fixed_epoch, git_query=job.git_query,
            memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
            accepted_condition_ids_sink=job.resumed_accepted_ids,
        )
        producer_resume_roles._require_cpu_busy_resume(job.resumed_bundle, job.resumed_attempts)
    # 既存結果の認証に新規採取の予算を消費しない。
    batch_started = time.monotonic()
    job.catalog_conditions = None
    job.catalog_manifest_pin = None
    job.catalog_plan_pin = None
    job.catalog_binary_refs = None
    if job.catalog_manifest_path is not None:
        (job.catalog_conditions, job.catalog_manifest_pin, job.catalog_plan_pin,
         job.catalog_binary_refs) = producer_catalog.load_catalog_conditions(job.root, job.catalog_manifest_path)
    job.resumed_ids = []
    if job.resumed_receipt is not None and job.resumed_bundle is not None:
        job.resumed_ids = [producer_receipts._attempt_condition_id(job.resumed_bundle, attempt) for attempt in job.resumed_attempts]
        gate.require(len(job.resumed_ids) == len(set(job.resumed_ids)), "resumed condition ids are duplicated")
    job.resumed_id_set = set(job.resumed_ids)
    catalog_rows: list[gate.JsonObject] = [
        {"condition_id": condition["condition_id"]} for condition in job.catalog_conditions or []
    ]
    job.selected_ids = [_row_condition_id(row) for row in _select_batch_rows(catalog_rows, job.resumed_id_set, job.max_conditions, job.condition_ids)]
    job.batch_deadline = producer_batch._batch_deadline(batch_started, job.batch_mode, len(job.selected_ids))
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    # 生成済みJSとsourceの同期が未確認のcandidateをビルド・計測しない。
    job.origin_bundle = None
    job.origin_artifact = None
    job.fixed_source_end = None
    if job.fixed_epoch is not None:
        remote_evidence.validate_fixed_epoch_candidate_origin(
            job.fixed_epoch["directory"], job.root, job.fixed_epoch["manifest_sha256"],
            job.fixed_epoch["artifact_path"], job.fixed_epoch["artifact_sha256"], job.fixed_epoch["head"],
            git_query=job.git_query,
        )
        job.origin_bundle = gate.Bundle(job.fixed_epoch["directory"])
        job.origin_artifact = cast(FilePin, job.origin_bundle.relative_reference(
            job.fixed_epoch["artifact_path"], job.fixed_epoch["artifact_sha256"]))

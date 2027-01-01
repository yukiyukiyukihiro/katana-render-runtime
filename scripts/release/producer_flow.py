from __future__ import annotations

from pathlib import Path
from collections.abc import Sequence

from performance_production import PerformanceRun
from produce_admission import _admission
from produce_arms import _arms
from produce_bundle import _bundle
from produce_epoch import _epoch
from produce_execution import _execution
from produce_expectations import _expectations
from produce_manifest import _manifest
from produce_reference import _reference
from produce_request import _request
from produce_sealing import _sealing
from produce_transport import _transport
from producer_input_types import FixedEpochContextInput


def produce(root: Path, output: Path, capacity_document: Path | None = None,
            capacity_document_sha256: str | None = None,
            catalog_manifest_path: Path | None = None, *,
            _allow_legacy_diagnostic: bool = False,
            _allow_catalog_diagnostic: bool = False,
            max_conditions: int | None = None,
            condition_ids: Sequence[str] | None = None,
            resume_batch: Path | None = None,
            reference_parent_wrapper: Path | None = None,
            reference_parent_wrapper_sha256: str | None = None,
            fixed_epoch: FixedEpochContextInput | None = None) -> None:
    job = PerformanceRun()
    job.root = root
    job.output = output
    job.capacity_document = capacity_document
    job.capacity_document_sha256 = capacity_document_sha256
    job.catalog_manifest_path = catalog_manifest_path
    job._allow_legacy_diagnostic = _allow_legacy_diagnostic
    job._allow_catalog_diagnostic = _allow_catalog_diagnostic
    job.max_conditions = max_conditions
    job.condition_ids = condition_ids
    job.resume_batch = resume_batch
    job.reference_parent_wrapper = reference_parent_wrapper
    job.reference_parent_wrapper_sha256 = reference_parent_wrapper_sha256
    job.fixed_epoch = fixed_epoch
    _request(job)
    _reference(job)
    _admission(job)
    _arms(job)
    _manifest(job)
    _epoch(job)
    _expectations(job)
    _execution(job)
    _transport(job)
    _bundle(job)
    _sealing(job)

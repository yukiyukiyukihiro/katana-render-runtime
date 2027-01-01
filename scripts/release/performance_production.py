from __future__ import annotations

from pathlib import Path
from collections.abc import Callable, Sequence
import verify_html_performance_evidence as gate
import html_performance_reference as reference

from producer_build_identity import ArmBuildResult
from producer_build_sources import BuildSourceInputs, FreshReferenceInputs
from producer_input_types import (
    ArmPin, CatalogCondition, ContextSnapshot, EpochContextSnapshot, FilePin,
    FixedEpochContextInput, OperationPlan,
)
from producer_plan_types import CapacityBinding, ExpectedPerformance


class PerformanceRun:
    _allow_catalog_diagnostic: bool
    _allow_legacy_diagnostic: bool
    after_context: ContextSnapshot | EpochContextSnapshot
    all_condition_ids: list[str]
    all_measurement_rows: list[gate.JsonObject]
    approved: FilePin
    arms: dict[str, ArmPin]
    batch_deadline: float | None
    batch_failure: BaseException | None
    batch_mode: bool
    before_context: ContextSnapshot | EpochContextSnapshot
    before_pin: FilePin
    binaries: dict[str, Path]
    binary_refs: dict[str, gate.JsonObject]
    binding: CapacityBinding
    build_artifact_refs: dict[str, FilePin]
    build_inputs: BuildSourceInputs
    build_pins: list[FilePin]
    builds: dict[str, ArmBuildResult]
    bundle: Path
    capacity_configs: list[Path]
    capacity_document: Path | None
    capacity_document_sha256: str | None
    catalog_binary_refs: gate.CatalogBinaryRefs | None
    catalog_capture_validation: gate.JsonObject | None
    catalog_capture_validation_pin: FilePin | None
    catalog_conditions: list[CatalogCondition] | None
    catalog_manifest_path: Path | None
    catalog_manifest_pin: FilePin | None
    catalog_plan_pin: FilePin | None
    checkout_sources: list[tuple[str, gate.SourceRecords]]
    checkpoint_pins: list[FilePin]
    completed_rows: list[gate.JsonObject]
    condition_ids: Sequence[str] | None
    condition_transport_refs: list[FilePin]
    dom: Path | None
    end_pin: FilePin
    environment_sha: str
    expected_all: list[tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin]]
    fixed_context_pin: FilePin | None
    fixed_epoch: FixedEpochContextInput | None
    fixed_pair: gate.JsonObject | None
    fixed_source_end: FilePin | None
    fixture: Path | None
    flags: dict[str, bool]
    fresh_inputs: FreshReferenceInputs | None
    fresh_reference: reference.ActiveReference | None
    git_query: gate.GitQuery
    harness: Path
    head: str
    initial: gate.JsonObject
    input_paths: list[Path]
    inventory_digest: str
    lifecycle: Path
    lock: Path
    max_conditions: int | None
    measurement_rows: list[gate.JsonObject]
    origin_artifact: FilePin | None
    origin_bundle: gate.Bundle | None
    output: Path
    plan: OperationPlan | None
    plan_path: Path | None
    plan_pin: FilePin | None
    planned: dict[str, ExpectedPerformance]
    planned_transport_refs: list[FilePin]
    preflight_transport_refs: list[FilePin]
    program_head: str
    program_records: gate.SourceRecords
    reference_contract: gate.JsonObject | None
    reference_parent_wrapper: Path | None
    reference_parent_wrapper_sha256: str | None
    reference_proof: reference.ReferenceParentProof | None
    reference_sources: dict[str, Path]
    reference_transport_refs: list[FilePin]
    reference_wrapper_pin: FilePin | None
    refs: list[FilePin]
    require_source_stable: Callable[[str], None]
    resume_batch: Path | None
    resumed_accepted_ids: list[str]
    resumed_attempts: list[dict[str, FilePin]]
    resumed_bundle: gate.Bundle | None
    resumed_id_set: set[str]
    resumed_ids: list[str]
    resumed_receipt: gate.JsonObject | None
    retention_diagnostics: list[gate.JsonObject]
    retention_transport_pins: list[FilePin]
    root: Path
    selected_ids: list[str]
    source_end: FilePin
    source_records: gate.SourceRecords
    target: Path
    transport_attempts: list[dict[str, FilePin]]
    transport_bundles: list[gate.Bundle]
    worker_attempt_pins: list[FilePin]

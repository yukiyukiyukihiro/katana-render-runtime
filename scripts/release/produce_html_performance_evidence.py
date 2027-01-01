#!/usr/bin/env python3
"""公開対象のclean sourceからbaseline/candidateを実行して3幅のpaired証跡を生成する。"""
from __future__ import annotations

from producer_limits import LOCAL_CAPACITY_BASELINE as LOCAL_CAPACITY_BASELINE, LOCAL_CAPACITY_THRESHOLD as LOCAL_CAPACITY_THRESHOLD
from measurement_command import _measurement_command as _measurement_command
from measurement_descriptors import (
    _native_raw_fd_closure as _native_raw_fd_closure,
    _writable_raw_holders as _writable_raw_holders,
    native_raw_fd_observer_path as native_raw_fd_observer_path,
)
from measurement_limits import (
    BATCH_WORK_BUDGET_SECONDS as BATCH_WORK_BUDGET_SECONDS,
    BatchBudgetExhausted as BatchBudgetExhausted, MAX_WORKER_ATTEMPTS as MAX_WORKER_ATTEMPTS,
    MAX_WORKER_LOAD as MAX_WORKER_LOAD,
    MEASUREMENT_CLEANUP_SECONDS as MEASUREMENT_CLEANUP_SECONDS,
    MEASUREMENT_LIMITS as MEASUREMENT_LIMITS,
    MEASUREMENT_TERM_SECONDS as MEASUREMENT_TERM_SECONDS, MeasurementRole as MeasurementRole,
    _batch_policy_accepted as _batch_policy_accepted,
    _require_batch_budget as _require_batch_budget,
)
from measurement_native import (
    NativeCliCommandEvidence as NativeCliCommandEvidence,
    WorkerAttemptObservation as WorkerAttemptObservation, command as command,
    observe_native_cli_command as observe_native_cli_command,
)
from measurement_process import (
    _close_measurement_group as _close_measurement_group,
    _measurement_exit as _measurement_exit,
    _measurement_group_exists as _measurement_group_exists,
)
from measurement_state import Measurement as Measurement
from performance_production import PerformanceRun as PerformanceRun
from produce_bundle import _bundle as _bundle
from produce_manifest import _manifest as _manifest
from produce_reference import _reference as _reference
from produce_request import _request as _request
from producer_arm_build import guarded_arm_build as guarded_arm_build
from producer_batch import (
    _batch_deadline as _batch_deadline, _batch_formal_acceptance as _batch_formal_acceptance,
    _batch_mode as _batch_mode, _catalog_ordered_attempts as _catalog_ordered_attempts,
    _finalize_with_failure_receipt as _finalize_with_failure_receipt,
    _seal_failed_batch as _seal_failed_batch, _select_batch_rows as _select_batch_rows,
)
from producer_blobs import (
    _clone_transport_file as _clone_transport_file,
    _program_storage_path as _program_storage_path,
    _program_transport_blobs as _program_transport_blobs,
    _program_transport_sources as _program_transport_sources,
)
from producer_build_identity import (
    ArmBuildResult as ArmBuildResult, _bytes as _bytes,
    cargo_build_artifacts as cargo_build_artifacts, expected_build as expected_build,
    freeze_binary as freeze_binary,
)
from producer_build_locks import candidate_build_locks as candidate_build_locks
from producer_build_sources import (
    BuildSourceInputs as BuildSourceInputs, FreshReferenceInputs as FreshReferenceInputs,
    create_fresh_reference_inputs as create_fresh_reference_inputs,
    resume_fresh_reference_inputs as resume_fresh_reference_inputs,
    write_build_source_inputs as write_build_source_inputs,
)
from producer_capacity import ExpectedBuild as ExpectedBuild, load_capacity_binding as load_capacity_binding
from producer_capture import (
    _catalog_operation_stream as _catalog_operation_stream,
    _validate_catalog_capture_envelope as _validate_catalog_capture_envelope,
    validate_interaction as validate_interaction,
    write_condition_checkpoint as write_condition_checkpoint,
)
from producer_catalog import load_catalog_conditions as load_catalog_conditions
from producer_cli import main as main
from producer_condition_policy import (
    _condition_measurement_policy as _condition_measurement_policy,
    _condition_result as _condition_result,
    _known_fragment_failure_sequence as _known_fragment_failure_sequence,
)
from producer_context import (
    _live_checkout as _live_checkout, context as context, file_state as file_state,
    inventory as inventory,
)
from producer_environment import (
    WORKER_METADATA_KEYS as WORKER_METADATA_KEYS, _environment_sha256 as _environment_sha256,
    _performance_worker_environment as _performance_worker_environment,
    _worker_environment_projection as _worker_environment_projection,
    _worker_runtime_identity as _worker_runtime_identity,
)
from producer_epoch_resume import (
    _validate_epoch_resume_contexts as _validate_epoch_resume_contexts,
    _validate_resume_batch as _validate_resume_batch,
)
from producer_files import (
    _validate_planned_executable as _validate_planned_executable, encoded as encoded,
    write as write,
)
from producer_flow import produce as produce
from producer_input_types import (
    ArmPin as ArmPin, BatchOptions as BatchOptions, CatalogCondition as CatalogCondition,
    CatalogOperationPlan as CatalogOperationPlan, ContextSnapshot as ContextSnapshot,
    EpochContextSnapshot as EpochContextSnapshot, FilePin as FilePin,
    FixedEpochContextInput as FixedEpochContextInput, OperationPlan as OperationPlan,
    Provenance as Provenance, SizedFilePin as SizedFilePin, SourceFile as SourceFile,
    ToolContext as ToolContext, Viewport as Viewport,
)
from producer_limits import (
    HISTORICAL_CAPACITY_BASELINE as HISTORICAL_CAPACITY_BASELINE,
    PROTECTED_REGISTRY_SCHEMA as PROTECTED_REGISTRY_SCHEMA,
)
from producer_pins import (
    _catalog_pair_manifest_fields as _catalog_pair_manifest_fields,
    _pinned_file as _pinned_file, _pinned_json as _pinned_json,
    capacity_transport_refs as capacity_transport_refs,
)
from producer_plan_types import (
    CapacityBinding as CapacityBinding,
    ConditionWorkerCollection as ConditionWorkerCollection,
    ExpectedPerformance as ExpectedPerformance,
)
from producer_proof import produce_candidate_build_proof as produce_candidate_build_proof
from producer_receipts import (
    BATCH_RECEIPT_SCHEMA as BATCH_RECEIPT_SCHEMA,
    BATCH_RECEIPT_SCHEMA_V2 as BATCH_RECEIPT_SCHEMA_V2,
    _attempt_condition_id as _attempt_condition_id,
    _reassessment_candidates as _reassessment_candidates,
    _receipt_file_pin as _receipt_file_pin,
    _validate_live_epoch_inputs as _validate_live_epoch_inputs,
    write_batch_receipt as write_batch_receipt,
)
from producer_reference import (
    expected_arm_pins as expected_arm_pins, load_reference_parent as load_reference_parent,
    require_frozen_binary as require_frozen_binary,
)
from producer_resume import load_closed_batch as load_closed_batch
from producer_resume_builds import (
    _resume_builds as _resume_builds,
    _resume_catalog_validation_pin as _resume_catalog_validation_pin,
    _resume_fixed_source_pins as _resume_fixed_source_pins,
    _validate_empty_resume_builds as _validate_empty_resume_builds,
)
from producer_resume_plan import (
    _completed_batch_ids as _completed_batch_ids,
    _measured_phase_record_count as _measured_phase_record_count,
    _resume_candidate_snapshot_pin as _resume_candidate_snapshot_pin,
    _resume_condition_plan as _resume_condition_plan,
    _resume_context_pin as _resume_context_pin,
    _resume_legacy_source_before as _resume_legacy_source_before,
    _saved_phase_record_count as _saved_phase_record_count,
)
from producer_resume_roles import (
    _require_cpu_busy_resume as _require_cpu_busy_resume,
    _validate_resume_worker_roles as _validate_resume_worker_roles,
)
from producer_seal import (
    _verify_and_seal_catalog_batch as _verify_and_seal_catalog_batch,
    _verify_completed_host_load as _verify_completed_host_load,
    write_formal_verification_receipt as write_formal_verification_receipt,
)
from producer_source import _make_git_query as _make_git_query, source as source
from producer_transport import write_transport_bundle as write_transport_bundle
from producer_transport_plan import (
    _condition_pin_file as _condition_pin_file,
    _condition_provenance as _condition_provenance,
    _planned_transport_refs as _planned_transport_refs,
    _preflight_condition_transport_refs as _preflight_condition_transport_refs,
    _preflight_planned_transport as _preflight_planned_transport,
    _validate_planned_inputs as _validate_planned_inputs,
)
from producer_worker_pairs import _collect_condition_worker_pairs as _collect_condition_worker_pairs
from producer_worker_report import _build_worker_report as _build_worker_report
from worker_attempt_files import (
    await_quiet as await_quiet, binary_sha_or_none as binary_sha_or_none,
    worker_attempts_directory as worker_attempts_directory, worker_sample as worker_sample,
    worker_started_from_lifecycle as worker_started_from_lifecycle,
    write_exclusive as write_exclusive,
)
from worker_attempt_streams import (
    _append_worker_attempt_pins as _append_worker_attempt_pins,
    _worker_failure_can_continue as _worker_failure_can_continue,
)
from worker_observation import observe_worker_attempt as observe_worker_attempt
from worker_sample_collection import collect_worker_sample as collect_worker_sample


if __name__ == "__main__":
    main()

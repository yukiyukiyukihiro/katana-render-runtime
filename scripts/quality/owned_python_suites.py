"""検証用Pythonスイートと担当モジュールの対応。"""

DEBUG_OBJECT_ENTRY = "scripts/build/cargo_capacity_guard_debug_object_ownership_test.py"
GROUPS = {
    "scripts/build/cargo_capacity_guard_active_profile_test.py": "capacity_active_profile_cases_",
    "scripts/build/cargo_capacity_guard_build_profile_test.py": "capacity_build_profile_cases_",
    "scripts/build/cargo_capacity_guard_build_script_ownership_test.py": "capacity_build_script_ownership_cases_",
    "scripts/build/cargo_capacity_guard_build_selection_test.py": "capacity_build_selection_cases_",
    "scripts/build/cargo_capacity_guard_different_flags_ownership_test.py": "capacity_different_flags_ownership_cases_",
    "scripts/build/cargo_capacity_guard_native_cli_observation_test.py": "capacity_native_cli_observation_cases_",
    "scripts/build/cargo_capacity_guard_selected_cache_ownership_test.py": "capacity_selected_cache_ownership_cases_",
    "scripts/build/cargo_capacity_guard_state_test.py": "capacity_schema_cases_",
    "scripts/build/cargo_capacity_guard_test.py": "capacity_guard_cases_",
    "scripts/build/cargo_capacity_guard_validation_test.py": "capacity_validation_cases_",
    "scripts/release/cleanup_release_state_test.py": "cleanup_release_state_cases_",
    "scripts/release/html_performance_memory_evidence_test.py": "performance_memory_evidence_cases_",
    "scripts/release/html_performance_memory_policy_test.py": "performance_memory_policy_cases_",
    "scripts/release/html_performance_observer_artifact_test.py": "performance_observer_artifact_cases_",
    "scripts/release/html_performance_promotion_test.py": "performance_promotion_cases_",
    "scripts/release/html_performance_reference_test.py": "performance_reference_cases_",
    "scripts/release/html_performance_retained_runs_test.py": "performance_retained_runs_cases_",
    "scripts/release/html_performance_retention_evidence_test.py": "performance_retention_evidence_cases_",
    "scripts/release/html_performance_source_materialization_test.py": "performance_source_materialization_cases_",
    "scripts/release/html_performance_source_reuse_cli_test.py": "performance_source_reuse_cli_cases_",
    "scripts/release/mermaid_just_raster_session_contract_test.py": "mermaid_just_raster_session_contract_cases_",
    "scripts/release/native_cli_observation_view_test.py": "native_cli_observation_view_cases_",
    "scripts/release/native_coverage_local_anchor_test.py": "native_coverage_local_anchor_cases_",
    "scripts/release/native_coverage_local_context_test.py": "native_coverage_local_context_cases_",
    "scripts/release/native_coverage_local_result_test.py": "native_coverage_local_result_cases_",
    "scripts/release/native_coverage_result_cli_test.py": "native_coverage_result_cli_cases_",
    "scripts/release/native_coverage_result_test.py": "native_coverage_result_cases_",
    "scripts/release/local_macos_preallocation_test.py": "local_macos_preallocation_",
    "scripts/release/native_coverage_reuse_test.py": "native_coverage_reuse_",
    "scripts/release/html_performance_epoch_reuse_test.py": "epoch_reuse_",
    "scripts/release/verify_release_target_test.py": "release_target_cases_",
    "scripts/release/native_nextest_retry_library_contract_test.py": "native_nextest_retry_library_contract_cases_",
    "scripts/release/publish_crates_test.py": "publish_crates_cases_",
    "scripts/release/run_html_performance_test.py": "run_html_performance_cases_",
    "scripts/release/runtime_script_cache_cli_test.py": "runtime_script_cache_cli_cases_",
    "scripts/release/runtime_script_identity_test.py": "runtime_script_identity_cases_",
    "scripts/release/runtime_script_producer_test.py": "runtime_script_producer_cases_",
    "scripts/release/runtime_script_result_test.py": "runtime_script_result_cases_",
    "scripts/release/toml_loader_test.py": "toml_loader_cases_",
    "scripts/release/update_html_performance_harness_lock_test.py": "update_performance_harness_lock_cases_",
    "scripts/hooks/full_check_admission_test.py": "admission_cases_",
    "scripts/hooks/local_review_snapshot_test.py": "snapshot_cases_",
    "scripts/hooks/local_review_windows_job_test.py": "windows_job_cases_",
    "scripts/hooks/pre_push_head_guard_test.py": "head_guard_cases_",
    "scripts/hooks/pre_push_test.py": "dispatcher_cases_",
    "scripts/hooks/release_self_review_gate_test.py": "self_review_cases_",
    "scripts/hooks/run_locked_command_test.py": "locked_command_cases_",
    "scripts/hooks/verify_push_issue_test.py": "push_issue_cases_",
    "scripts/mermaid/produce_raster_process_evidence_test.py": "raster_process_cases_",
    "scripts/quality/cargo_shear_unlinked_source_gate_test.py": "shear_cases_",
    "scripts/quality/owned_python_owner_contract_test.py": "moon_owner_cases_",
    "scripts/quality/runtime_script_moon_cas_test.py": "cas_environment_cases_",
    "scripts/validation-timing/test_measure.py": "measure_cases_",

    "scripts/build/cargo_capacity_guard_state_integration_test.py": "capacity_state_cases_",
    "scripts/release/runtime_script_tool_fingerprint_inputs_test.py": "fingerprint_cases_",
    "scripts/release/local_macos_evidence_test.py": "mac_cases_",
    "scripts/release/local_macos_workflow_contract_test.py": "mac_workflow_cases_",
    "scripts/release/local_html_performance_evidence_test.py": "local_html_proof_cases_",
    "scripts/hooks/run_parallel_checks_test.py": "run_parallel_cases_",
    "scripts/hooks/local_review_test.py": "local_review_cases_",
    "scripts/release/release_workflow_contract_test.py": "release_workflow_cases_",
    "scripts/release/verify_ci_quality_evidence_test.py": "ci_quality_cases_",
    "scripts/release/verify_completed_release_context_test.py": "completed_release_cases_",
    "scripts/mermaid/native_cli_build_producer_test.py": "native_build_cases_",
    "scripts/build/cargo_capacity_guard_library_alias_ownership_test.py": "cargo_capacity_guard_library_alias_ownership_test_",
    DEBUG_OBJECT_ENTRY: "debug_object_cases_",
    "scripts/release/verify_dependency_freshness_test.py": "freshness_cases_",
    "scripts/release/produce_html_performance_evidence_test.py": "producer_",
    "scripts/release/verify_html_performance_evidence_test.py": "proof_",
    "scripts/release/html_performance_source_reuse_test.py": "source_reuse_cases_",
}

EXACT_MODULES = {
    "verify_release_target_test": {
        "release_case",
        "release_history_cases",
        "release_manifest_cases",
        "release_rejected_trees",
        "release_squash_cases",
        "release_transition_cases",
    },
}

SUPPORT_MODULES = {
    "freshness_cases_": {"freshness_svg_case", "freshness_catalog_case"},
    "mac_cases_": {"mac_fixture_base"},
    "local_macos_preallocation_": {"mac_fixture_base"},
    "epoch_reuse_": {"epoch_reuse_fixture"},
    "local_html_proof_cases_": {"local_html_proof_fixture"},
}

# 分割されたテストは、入口から辿れないと通常のunittest検査から漏れる。
REQUIRED_OWNER_ENTRIES = {
    "scripts/release/local_macos_preallocation_test.py":
        "scripts/release/local_macos_preallocation_test.py",
    "scripts/release/native_coverage_reuse_test.py":
        "scripts/release/native_coverage_reuse_test.py",
    "scripts/release/epoch_reuse_worker.py":
        "scripts/release/html_performance_epoch_reuse_test.py",
    "scripts/release/epoch_reuse_capacity.py":
        "scripts/release/html_performance_epoch_reuse_test.py",
    "scripts/release/epoch_reuse_context.py":
        "scripts/release/html_performance_epoch_reuse_test.py",
    "scripts/release/epoch_reuse_transport.py":
        "scripts/release/html_performance_epoch_reuse_test.py",
    "scripts/release/release_history_cases.py":
        "scripts/release/verify_release_target_test.py",
    "scripts/release/release_manifest_cases.py":
        "scripts/release/verify_release_target_test.py",
    "scripts/release/release_squash_cases.py":
        "scripts/release/verify_release_target_test.py",
    "scripts/release/release_transition_cases.py":
        "scripts/release/verify_release_target_test.py",
}

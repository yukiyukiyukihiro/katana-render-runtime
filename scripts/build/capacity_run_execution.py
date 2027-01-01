from __future__ import annotations
import capacity_baseline
import capacity_build_profile
import capacity_coverage_storage
import capacity_nextest
import capacity_swiftpm
import capacity_values

import json
import os
import subprocess
import sys
import time
from cargo_capacity_guard_lock import (is_successful_build)
import cargo_capacity_guard_state as capacity_state

from capacity_baseline import load_state
from capacity_cleanup_result import _safe_incomplete_cleanup_below_hardcap, record_cleanup_result
from capacity_coverage_storage import coverage_cleanup_preflight
from capacity_nextest import _unwrap_cargo
from capacity_run import CapacityRun
from capacity_tools import coverage_tool_version
from capacity_values import _number


def _execution(job: CapacityRun) -> int:
    if (job.retained_root_collection and not job.args.dry_run
            and job.report.get("cleanup_status") == "failed"
            and isinstance(finite := job.report.get("finite_cleanup"), dict)
            and finite.get("error") == "insufficient closed inactive artifact capacity; active profiles retained"
            and finite.get("deleted_files") == 0 and finite.get("staged_paths") == []
            and finite.get("invalidated_profiles") == []):
        # 通常の選択的回収で足りない場合だけ、終了済みの兄弟profileへ範囲を広げる。
        cargo = job.args.command[:job.args.command.index("llvm-cov")]
        capacity_build_profile.validate_build_executable(job.root, job.args.command)
        before_state = capacity_baseline.state_identity(job.state_path)
        if job.expected_state_sha256 is not None:
            load_state(job.state_path, job.expected_state_sha256)
        threshold = int(_number(job.report["threshold_bytes"], "threshold bytes"))
        job.removed = capacity_coverage_storage._retire_root_coverage_siblings(
            job.root, job.target, cargo, job.protected_refs, job.retained_profiles, threshold,
        )
        if capacity_baseline.state_identity(job.state_path) != before_state:
            raise RuntimeError("capacity state changed during closed coverage profile cleanup")
        if job.removed:
            record_cleanup_result(job.report, job.target, 0, "closed coverage profile cleanup", False)
    if "cleanup_status" not in job.report:
        job.report["post_clean_bytes"] = None
        job.report["actual_removed_bytes"] = 0
        job.report["remaining_over_capacity"] = job.report["over_capacity"]
        if not job.report.get("metric_available", True):
            job.report["cleanup_status"] = "metric-unavailable"
        elif job.report["baseline_bytes"] is None:
            job.report["cleanup_status"] = "uncalibrated"
        else:
            job.report["cleanup_status"] = "not-needed" if not job.report["over_capacity"] else "skipped"
    if job.check_input_check is not None:
        job.check_input_check()
    job.report["removed"] = job.removed
    if job.args.print_json:
        capacity_values._write_text(sys.stdout, json.dumps(job.report, indent=2, sort_keys=True) + "\n")
    else:
        capacity_values._write_text(sys.stderr, json.dumps(job.report, sort_keys=True, separators=(",", ":")) + "\n")
    if job.args.dry_run or not job.args.command:
        if job.expected_state_sha256 is not None:
            load_state(job.state_path, job.expected_state_sha256)
        if job.require_capacity:
            admission_state_after = capacity_baseline.state_identity(job.state_path)
            if job.admission_state_before != admission_state_after:
                raise RuntimeError("capacity state changed during admission")
            bootstrap = job.report.get("baseline_bytes") is None and job.report.get("current_bytes") == 0
            admitted = (
                job.report.get("metric_available") is True
                and (job.report.get("baseline_bytes") is not None or bootstrap)
                and (
                    job.report.get("cleanup_status") in {"completed", "not-needed"}
                    or _safe_incomplete_cleanup_below_hardcap(job.report)
                    or (bootstrap and job.report.get("cleanup_status") == "uncalibrated")
                )
                and job.report.get("remaining_over_capacity") is False
            )
            if not admitted:
                return 1
            return 0
        return 1 if job.report["cleanup_status"] in {"incomplete", "failed"} else 0
    allow_incomplete_child = (
        (job.check_enabled or job.coverage is not None or job.coverage_diagnostic_inputs is not None)
        and not job.native_enabled
        and job.build_profile is None
        and job.library_alias is None
        and _safe_incomplete_cleanup_below_hardcap(job.report)
    )
    if job.report["over_capacity"] and job.report["cleanup_status"] != "completed" and not allow_incomplete_child:
        return 1
    if job.expected_state_sha256 is not None:
        load_state(job.state_path, job.expected_state_sha256)
    if job.check_input_check is not None:
        job.check_input_check()
    if job.coverage is not None:
        coverage_tool_version(job.root, job.args.command)
        if "nextest" in _unwrap_cargo(job.args.command):
            capacity_nextest.nextest_tool_version(job.root, job.args.command)
        coverage_cleanup_preflight(job.root, job.target, job.coverage[1], job.protected_refs)
        if job.expected_state_sha256 is not None:
            load_state(job.state_path, job.expected_state_sha256)
    if job.coverage_diagnostic_inputs is not None:
        coverage_tool_version(job.root, job.args.command)
        if "nextest" in _unwrap_cargo(job.args.command):
            capacity_nextest.nextest_tool_version(job.root, job.args.command)
        coverage_cleanup_preflight(job.root, job.target, job.coverage_diagnostic_inputs[1], job.protected_refs)
        if job.expected_state_sha256 is not None:
            load_state(job.state_path, job.expected_state_sha256)
    if job.native_enabled:
        from cargo_capacity_guard_native_cli_observation import observe
        return observe(
            job.native_admission, job.args.command, job.root, job.report,
            lambda: capacity_baseline.inspect(job.root, job.target, job.state_path, job.factor, job.native_admission.state_sha256),
        )
    else:
        completed = subprocess.run(job.args.command, cwd=job.root, env=os.environ.copy(), check=False)
    if job.expected_state_sha256 is not None:
        load_state(job.state_path, job.expected_state_sha256)
    is_build = is_successful_build(job.args.command)
    used = capacity_swiftpm.size_bytes(job.target)
    if job.expected_state_sha256 is None and completed.returncode == 0 and is_build and job.baseline_eligible and used is not None and used > 0 and "baseline_bytes" not in load_state(job.state_path):
        state = capacity_state.create_runner_measurement(job.root, job.target, used, time.time(), job.factor)
        capacity_baseline.save_state(job.state_path, state)
    return completed.returncode

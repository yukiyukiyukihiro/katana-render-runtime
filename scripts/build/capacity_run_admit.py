from __future__ import annotations
import capacity_baseline

from capacity_nextest import _unwrap_cargo
from capacity_policy import DEFAULT_FACTOR
from capacity_root_coverage import _root_coverage_commands
from capacity_run import CapacityRun


def _admit(job: CapacityRun) -> None:
    job.admission_state_before = capacity_baseline.state_identity(job.state_path) if job.require_capacity else None
    admission_expected_state_sha256 = (
        job.admission_state_before[2] if job.admission_state_before is not None else None
    )
    if (
        job.require_capacity and job.expected_state_sha256 is not None
        and job.expected_state_sha256 != admission_expected_state_sha256
    ):
        raise RuntimeError("expected capacity state SHA256 differs")
    job.report = capacity_baseline.inspect(
        job.root, job.target, job.state_path,
        job.factor,
        admission_expected_state_sha256 if job.require_capacity else job.expected_state_sha256,
    )
    if job.require_capacity and capacity_baseline.state_identity(job.state_path) != job.admission_state_before:
        raise RuntimeError("capacity state changed before eviction")
    if (job.coverage is not None or job.coverage_diagnostic_inputs is not None) and (job.report.get("metric_available", True) is not True
                                 or job.report["baseline_bytes"] is None):
        raise RuntimeError("coverage capacity admission requires a measured canonical baseline")
    if job.coverage is not None:
        job.report["coverage_inputs"] = {"domain": job.coverage_value, "action": job.coverage[0],
                                     "target": str(job.coverage[1]), "protected_references": job.protected_refs}
    if job.coverage_diagnostic_inputs is not None:
        job.report["coverage_diagnostic_inputs"] = {"domain": job.coverage_value, "action": job.coverage_diagnostic_inputs[0],
                                                 "target": str(job.coverage_diagnostic_inputs[1]),
                                                 "protected_references": job.protected_refs}
    if job.native_enabled:
        if (job.target != job.native_root / "target" or job.state_path != job.native_admission.state
                or job.factor != DEFAULT_FACTOR
                or job.expected_state_sha256 not in (None, job.native_admission.state_sha256)):
            raise RuntimeError("guard capacity inputs differ from native admission")
        from cargo_capacity_guard_native_cli_observation import validate_capacity_report
        validate_capacity_report(job.report, job.target)
    job.baseline_eligible = (
        job.report.get("metric_available", True) is True and job.report.get("current_bytes") == 0
    )
    job.report["baseline_eligible"] = job.baseline_eligible
    job.removed = []
    job.coverage_report = (
        job.coverage is not None and job.coverage[0] == "report"
        or job.coverage_diagnostic_inputs is not None and job.coverage_diagnostic_inputs[0] == "report"
    )
    job.retained_root_collection = (
        job.coverage is not None and job.coverage_value == "root"
        and job.coverage[1] / "krr-coverage" in job.retained_profiles
        and (job.coverage_collection or _unwrap_cargo(job.args.command)[1:]
             == _root_coverage_commands().clean_arguments())
    )

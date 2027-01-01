from __future__ import annotations
import measurement_limits
import producer_files
import worker_sample_collection

from pathlib import Path
from typing import cast
from collections.abc import Mapping
import verify_html_performance_evidence as gate

from producer_build_identity import ArmBuildResult
from producer_environment import _performance_worker_environment
from producer_input_types import ArmPin, FilePin, Viewport
from producer_plan_types import ConditionWorkerCollection, ExpectedPerformance
from producer_worker_report import _build_worker_report
from worker_attempt_files import worker_attempts_directory
from worker_attempt_streams import (
    _append_worker_attempt_pins, _baseline_slot_is_missing, _worker_failure_can_continue,
)


def _collect_condition_worker_pairs(
    *, folder: Path, row: Mapping[str, object], expected: ExpectedPerformance,
    fixture: Path, plan_path: Path, width: int, height: int, viewport: Viewport,
    builds: Mapping[str, ArmBuildResult], binaries: Mapping[str, Path],
    arms: Mapping[str, ArmPin], root: Path, lifecycle: Path, lock: Path,
    snapshot: FilePin, environment_sha: str, batch_deadline: float | None = None,
    capture_runtime_execution: bool = False, same_binary_control: bool = False,
) -> ConditionWorkerCollection:
    if same_binary_control:
        gate.require(builds["baseline"] == builds["candidate"]
                     and binaries["baseline"] == binaries["candidate"] == builds["candidate"].binary
                     and arms["candidate"]["binary_sha256"] == builds["candidate"].binary_sha256,
                     "same-binary diagnostic workers differ")
    order: list[gate.JsonObject] = []
    reports: list[Path] = []
    report_pins: list[FilePin] = []
    failures: list[gate.JsonObject] = []
    worker_attempt_pins: list[FilePin] = []
    baseline_failure: gate.JsonObject | None = None
    actual_phase_records = 0
    for pair in range(5):
        measurement_limits._require_batch_budget(batch_deadline)
        for arm in (("baseline", "candidate") if pair % 2 == 0 else ("candidate", "baseline")):
            measurement_limits._require_batch_budget(batch_deadline)
            binary = binaries[arm]
            report_path = folder / "reports" / f"{arm}-{pair}.json"
            raw_arm = ("candidate" if same_binary_control else gate.baseline_arm_id(expected)) \
                if arm == "baseline" else arm
            if _baseline_slot_is_missing(arm, baseline_failure):
                missing_failure: gate.JsonObject = {"status": "missing",
                    "reason": "baseline skipped after known fragment refusal",
                    "afterFailure": baseline_failure}
                failures.append(missing_failure)
                report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport,
                                              [], missing_failure)
                report_pin = producer_files.write(report_path, report)
                report_pins.append(report_pin)
                reports.append(report_path)
                order.append({"arm": arm, "pair_index": pair, "executable": str(binary),
                    "executable_sha256": arms[raw_arm]["binary_sha256"],
                    "output": str(report_path), "load_ratio_before": None,
                    "load_ratio_after": None, "workerLoads": [], "workerAttempts": [],
                    "status": "missing", "failure": missing_failure})
                continue
            provenance = expected["provenance"]
            environment = _performance_worker_environment(
                provenance["rustc"], provenance["cargo"],
                environment_sha, lock, snapshot)
            samples: list[gate.JsonObject] = []
            loads: list[dict[str, float]] = []
            worker_attempts: list[gate.JsonObject] = []
            failed_attempts: list[gate.JsonObject] = []
            try:
                for sample in range(5):
                    if capture_runtime_execution:
                        payload, sample_load, sample_attempts = worker_sample_collection.collect_worker_sample(
                            builds[arm], sample, fixture, report_path, plan_path, width, height,
                            viewport["scale"], root, environment, lifecycle,
                            worker_attempts_directory(folder, arm, pair), failed_attempts.extend,
                            batch_deadline=batch_deadline, capture_runtime_execution=True)
                    else:
                        payload, sample_load, sample_attempts = worker_sample_collection.collect_worker_sample(
                            builds[arm], sample, fixture, report_path, plan_path, width, height,
                            viewport["scale"], root, environment, lifecycle,
                            worker_attempts_directory(folder, arm, pair), failed_attempts.extend,
                            batch_deadline=batch_deadline)
                    samples.append(payload)
                    loads.append(sample_load)
                    worker_attempts.extend(sample_attempts)
                    worker_attempt_pins.extend(
                        cast(FilePin, attempt["attemptRecord"]) for attempt in sample_attempts)
            except BaseException as error:
                if not _worker_failure_can_continue(arm, failed_attempts, error, expected):
                    raise
                _append_worker_attempt_pins(worker_attempt_pins, failed_attempts)
                failed_record = failed_attempts[-1]
                condition = gate._object(expected.get("catalogCondition"),
                                         "non-comparable catalog condition")
                condition_id = gate._text(condition.get("condition_id"),
                                          "non-comparable condition id")
                fragment = gate.non_comparable_baseline_fragment(expected)
                gate.require(fragment is not None,
                             "known baseline fragment refusal lost its condition binding")
                worker_attempts.extend(failed_attempts)
                failure_load = {"before": failed_record["loadRatioBefore"],
                                "after": failed_record["loadRatioAfter"]}
                failure: gate.JsonObject = {"status": "nonComparable",
                    "reason": "known baseline fragment navigation refusal",
                    "conditionId": condition_id, "fragment": fragment,
                    "sample": failed_record["sample"], "attempt": failed_record["attempt"],
                    "actualExit": failed_record["actualExit"],
                    "errorType": type(error).__name__}
                failures.append(failure)
                baseline_failure = failure
                actual_phase_records += len(gate.PHASES) * len(samples)
                report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport,
                                              samples, failure)
                report_pin = producer_files.write(report_path, report)
                report_pins.append(report_pin)
                reports.append(report_path)
                order.append({"arm": arm, "pair_index": pair, "executable": str(binary),
                    "executable_sha256": arms[raw_arm]["binary_sha256"],
                    "output": str(report_path),
                    "load_ratio_before": failed_record["loadRatioBefore"],
                    "load_ratio_after": failed_record["loadRatioAfter"],
                    "workerLoads": loads, "failedWorkerLoads": [failure_load],
                    "workerAttempts": worker_attempts,
                    "status": "nonComparable", "failure": failure})
                continue
            report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport,
                                          samples, None)
            report_pin = producer_files.write(report_path, report)
            report_pins.append(report_pin)
            reports.append(report_path)
            actual_phase_records += len(gate.PHASES) * len(samples)
            order.append({"arm": arm, "pair_index": pair, "executable": str(binary),
                "executable_sha256": arms[raw_arm]["binary_sha256"],
                "output": str(report_path), "load_ratio_before": max(x["before"] for x in loads),
                "load_ratio_after": max(x["after"] for x in loads),
                "workerLoads": loads, "workerAttempts": worker_attempts})
    return ConditionWorkerCollection(order, reports, report_pins, failures,
                                     worker_attempt_pins, actual_phase_records)

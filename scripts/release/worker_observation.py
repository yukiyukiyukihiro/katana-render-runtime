from __future__ import annotations
import measurement_command
import measurement_limits
import worker_attempt_files

import math
import subprocess
from pathlib import Path
from collections.abc import Mapping
import verify_html_performance_evidence as gate
import html_performance_host_load as host_load

from measurement_limits import MAX_WORKER_LOAD
from measurement_native import WorkerAttemptObservation
from producer_build_identity import ArmBuildResult
from producer_input_types import FilePin
from worker_attempt_files import binary_sha_or_none, worker_started_from_lifecycle


def observe_worker_attempt(
    build: ArmBuildResult,
    sample: int,
    attempt: int,
    fixture: Path,
    report_path: Path,
    plan_path: Path,
    width: int,
    height: int,
    scale: int,
    cwd: Path,
    env: Mapping[str, str],
    log_directory: Path,
    *,
    batch_deadline: float | None = None,
    capture_runtime_execution: bool = False,
) -> WorkerAttemptObservation:
    probe = worker_attempt_files.await_quiet(batch_deadline)
    load_before = probe.before
    gate.require(math.isfinite(load_before) and 0 <= load_before <= MAX_WORKER_LOAD,
                 "worker pre-load did not reach quiet limit")
    binary_before = binary_sha_or_none(build.binary)
    if binary_before != build.binary_sha256:
        return WorkerAttemptObservation({
            "sample": sample, "attempt": attempt, "loadRatioBefore": load_before,
            "loadRatioAfter": None, "binarySha256Before": binary_before,
            "hostLoad": host_load.metadata(probe, None, None),
            "binarySha256After": None, "actualExit": None,
            "workerStarted": False, "accepted": False,
            "reason": "worker binary changed before measurement",
        }, None, None)
    measurement_limits._require_batch_budget(batch_deadline)
    argv = [str(build.binary), "--worker", str(sample), str(fixture), str(report_path),
            str(plan_path), str(width), str(height), str(scale)]
    lifecycle_paths: list[Path] = []
    runtime_observations: list[gate.JsonObject] = []
    result: subprocess.CompletedProcess[bytes] | None = None
    error: BaseException | None = None
    try:
        if capture_runtime_execution:
            result = measurement_command._measurement_command(argv, cwd=cwd, env=env, role="worker",
                log_directory=log_directory, check=False, lifecycle_sink=lifecycle_paths.append,
                runtime_execution_sink=runtime_observations.append)
        else:
            result = measurement_command._measurement_command(argv, cwd=cwd, env=env, role="worker",
                log_directory=log_directory, check=False, lifecycle_sink=lifecycle_paths.append)
    except BaseException as caught:
        error = caught
    lifecycle: FilePin | None = None
    if len(lifecycle_paths) == 1:
        lifecycle_path = lifecycle_paths[0]
        lifecycle = {"path": str(lifecycle_path.resolve()), "sha256": gate.sha256(lifecycle_path)}
    actual_exit = result.returncode if result is not None else None
    if capture_runtime_execution and result is None and len(lifecycle_paths) == 1:
        saved = gate.read_json(lifecycle_paths[0])
        exit_value = saved.get("exitCode")
        if type(exit_value) is int:
            actual_exit = exit_value
    worker_started: bool | None = True if result is not None else None
    if result is None and len(lifecycle_paths) == 1:
        worker_started = worker_started_from_lifecycle(lifecycle_paths[0])
    load_after: float | None = None
    during_seconds: float | None = None
    during_times: dict[str, float] | None = None
    load_error: BaseException | None = None
    if worker_started is True:
        try:
            load_after, during_seconds, during_times = host_load.finish(probe)
        except BaseException as caught:
            load_error = caught
            if isinstance(caught, host_load.NoObservation):
                during_seconds, during_times = caught.interval_seconds, caught.times
            if error is None and not isinstance(caught, host_load.NoObservation):
                error = caught
    binary_after = binary_sha_or_none(build.binary)
    record: gate.JsonObject = {
        "sample": sample, "attempt": attempt, "loadRatioBefore": load_before,
        "loadRatioAfter": load_after,
        "hostLoad": host_load.metadata(probe, during_seconds, during_times),
        "binarySha256Before": binary_before, "binarySha256After": binary_after,
        "actualExit": actual_exit, "lifecycle": lifecycle,
        "workerStarted": worker_started, "accepted": False,
    }
    if capture_runtime_execution and len(runtime_observations) == 1:
        record["runtimeExecution"] = runtime_observations[0]
    elif capture_runtime_execution and error is None:
        error = ValueError("worker runtime execution observation missing")
    if error is not None:
        record["reason"] = ("host load observation failed" if load_error is error
                            else "worker command raised")
        record["errorType"] = type(error).__name__
        if load_error is not None:
            record["hostLoadErrorType"] = type(load_error).__name__
    elif result is not None and result.returncode != 0:
        record["reason"] = "worker command exited nonzero"
    elif binary_after != build.binary_sha256:
        record["reason"] = "worker binary changed during measurement"
    elif isinstance(load_error, host_load.NoObservation):
        record["reason"] = "host load observation unavailable"
        record["hostLoadErrorType"] = type(load_error).__name__
    elif load_after is None or not math.isfinite(load_after) or not 0 <= load_after <= MAX_WORKER_LOAD:
        record["reason"] = "host load exceeded limit"
    return WorkerAttemptObservation(record, result, error)

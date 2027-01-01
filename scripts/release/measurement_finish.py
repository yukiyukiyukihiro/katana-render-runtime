from __future__ import annotations
import measurement_limits
import producer_files

import signal
import time
import verify_html_performance_evidence as gate

from measurement_process import _signal_interruption
from measurement_state import Measurement


def _finish(job: Measurement) -> None:
    if job.previous_mask is not None:
        try:
            signal.pthread_sigmask(signal.SIG_SETMASK, job.previous_mask)
            job.previous_mask = None
        except BaseException as error:
            job.cleanup_errors.append(error)
    if job.cleanup_errors:
        job.cleanup_failure = RuntimeError(
            "measurement cleanup failed: " + "; ".join(repr(error) for error in job.cleanup_errors)
        )
    runtime_execution: gate.JsonObject | None = None
    if job.runtime_execution_sink is not None:
        runtime_execution = {"schema": "krr-html-worker-runtime-execution-v1",
                             "binaryIdentityBefore": job.runtime_before,
                             "binaryIdentityAfter": job.runtime_after,
                             **(job.runtime_environment if job.runtime_environment is not None else {})}
        runtime_error = job.runtime_failure
        if runtime_error is None and (job.runtime_before is None or job.runtime_after is None):
            runtime_error = job.primary if job.primary is not None else ValueError("runtime observation incomplete")
        if runtime_error is not None:
            runtime_execution["observationErrorType"] = type(runtime_error).__name__
    try:
        producer_files.write(job.folder / "lifecycle.json", {
            "schema": "krr-performance-command-lifecycle-v1", "argv": list(job.args), "role": job.role,
            "cwd": str(job.cwd) if job.cwd is not None else None, "identity": job.identity,
            "runLimitSeconds": measurement_limits.MEASUREMENT_LIMITS[job.role], "cleanupLimitSeconds": measurement_limits.MEASUREMENT_CLEANUP_SECONDS,
            "elapsedSeconds": time.monotonic() - job.started, "groupClosed": job.closed,
            "rawFdsClosed": job.raw_closed,
            "exitCode": job.process.returncode if job.process is not None else None,
            "failure": repr(job.primary) if job.primary is not None else None,
            "cleanupFailure": repr(job.cleanup_failure) if job.cleanup_failure is not None else None,
            "exitedLeaderSignalObservations": job.signal_observations,
            "raw": [{"path": str(path), "sha256": gate.sha256(path) if job.closed else None}
                    for path in (job.stdout_path, job.stderr_path)],
            **({"runtimeExecution": runtime_execution} if runtime_execution is not None else {}),
            **({"nativeRawFdClosure": job.native_closure, "descendantClosureProved": False}
               if job.native_attempt_token is not None else {}),
        })
        if job.lifecycle_sink is not None:
            job.lifecycle_sink(job.folder / "lifecycle.json")
        if job.runtime_execution_sink is not None and runtime_execution is not None:
            job.runtime_execution_sink(runtime_execution)
    except BaseException as error:
        job.lifecycle_failure = error
    finally:
        for restored_signum, handler in job.previous_handlers.items():
            signal.signal(restored_signum, handler)
        if job.pending and job.primary is None:
            # lifecycle.jsonの記録境界後の割込みは記録を書き換えず、呼出元へ必ず伝える。
            pending_signum = job.pending.pop(0)
            job.signal_observations.append(f"signal {pending_signum} received while lifecycle was being recorded")
            job.primary = _signal_interruption(pending_signum)

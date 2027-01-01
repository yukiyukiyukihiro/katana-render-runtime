from __future__ import annotations
import measurement_descriptors
import producer_environment

import signal
import subprocess
import verify_html_performance_evidence as gate

from measurement_process import _signal_interruption
from measurement_state import Measurement


def _close(job: Measurement) -> None:
    job.raw_closed = True
    if job.native_attempt_token is not None:
        job.raw_closed = False
        try:
            if job.cleanup_deadline is None:
                raise ValueError("native cleanup deadline missing")
            job.native_closure = measurement_descriptors._native_raw_fd_closure((job.stdout_path, job.stderr_path), job.raw_identities,
                                                   job.cwd, job.env, job.native_attempt_token, job.cleanup_deadline,
                                                   project_environment=job.runtime_execution_sink is not None)
            gate.require(job.native_closure["holders"] == [], "native raw output has unknown writable holders; no unknown PID is signalled")
            job.raw_closed = True
        except BaseException as error:
            job.cleanup_errors.append(error)
            if job.primary is None:
                job.primary = error
    mask_to_restore = job.previous_mask
    if mask_to_restore is not None:
        try:
            signal.pthread_sigmask(signal.SIG_SETMASK, mask_to_restore)
            job.previous_mask = None
        except BaseException as error:
            job.cleanup_errors.append(error)
            try:
                signal.pthread_sigmask(signal.SIG_SETMASK, mask_to_restore)
                job.previous_mask = None
            except BaseException as retry_error:
                job.cleanup_errors.append(retry_error)
    if job.pending:
        job.signal_observations.extend(f"signal {pending_signum} deferred until cleanup completed"
                                   for pending_signum in job.pending)
        if job.primary is None:
            job.primary = _signal_interruption(job.pending[0])
        job.pending.clear()
    if job.runtime_execution_sink is not None and job.process is not None and job.closed:
        try:
            if job.runtime_before is None or job.runtime_environment is None:
                raise ValueError("worker runtime observation missing")
            job.runtime_after = producer_environment._worker_runtime_identity(job.args[0])
            gate.require(job.runtime_before == job.runtime_after, "worker runtime identity changed")
        except BaseException as error:
            job.runtime_failure = error
            if job.primary is None:
                job.primary = error
    if job.primary is None:
        if job.process is None or not job.closed:
            raise ValueError("measurement process closure missing")
        returncode = gate._integer(job.process.returncode, "measurement exit code")
        job.result = subprocess.CompletedProcess(list(job.args), returncode,
            job.stdout_path.read_bytes() if job.interaction is None else b"",
            job.stderr_path.read_bytes() if job.interaction is None else b"")
        if job.check:
            job.result.check_returncode()

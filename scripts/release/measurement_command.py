from __future__ import annotations

import subprocess
from pathlib import Path
from collections.abc import Callable, Mapping, Sequence
import verify_html_performance_evidence as gate

from measurement_close import _close
from measurement_finish import _finish
from measurement_limits import MeasurementRole
from measurement_spawn import _spawn
from measurement_state import Measurement, _prepare_process


def _measurement_command(args: Sequence[str], *, role: MeasurementRole, log_directory: Path,
                         cwd: Path | None = None, env: Mapping[str, str] | None = None,
                         check: bool = True, input_bytes: bytes | None = None,
                         lifecycle_sink: Callable[[Path], None] | None = None,
                         native_attempt_token: str | None = None,
                         runtime_execution_sink: Callable[[gate.JsonObject], None] | None = None,
                         interaction: Callable[[subprocess.Popen[bytes], Path, float], None] | None = None,
                         ) -> subprocess.CompletedProcess[bytes]:
    job = Measurement()
    job.args = args
    job.role = role
    job.log_directory = log_directory
    job.cwd = cwd
    job.env = env
    job.check = check
    job.input_bytes = input_bytes
    job.lifecycle_sink = lifecycle_sink
    job.native_attempt_token = native_attempt_token
    job.runtime_execution_sink = runtime_execution_sink
    job.interaction = interaction
    _prepare_process(job)
    try:
        _spawn(job)
        _close(job)
    except BaseException as error:
        if job.primary is None:
            job.primary = error
        else:
            job.cleanup_errors.append(error)
    finally:
        _finish(job)
    if job.cleanup_failure is not None or job.lifecycle_failure is not None:
        failures = [label + ": " + repr(error) for label, error in (
            ("primary", job.primary), ("cleanup", job.cleanup_failure), ("lifecycle record", job.lifecycle_failure)
        ) if error is not None]
        message = "measurement cleanup failed" if job.cleanup_failure is not None else "measurement lifecycle record write failed"
        raise RuntimeError(message + "; " + "; ".join(failures)) from job.primary or job.cleanup_failure or job.lifecycle_failure
    if job.primary is not None:
        if isinstance(job.primary, subprocess.TimeoutExpired) and job.closed and job.interaction is None:
            job.primary.output, job.primary.stderr = job.stdout_path.read_bytes(), job.stderr_path.read_bytes()
        raise job.primary
    if job.result is None:
        raise ValueError("measurement result missing")
    return job.result

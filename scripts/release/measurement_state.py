from __future__ import annotations
import measurement_limits

import os
import subprocess
import time
import tempfile
from pathlib import Path
from types import FrameType
from collections.abc import Callable, Iterable, Mapping, Sequence
import verify_html_performance_evidence as gate

from measurement_limits import MeasurementRole


class Measurement:
    args: Sequence[str]
    check: bool
    cleanup_deadline: float | None
    cleanup_errors: list[BaseException]
    cleanup_failure: BaseException | None
    closed: bool
    cwd: Path | None
    env: Mapping[str, str] | None
    folder: Path
    identity: gate.JsonObject
    input_bytes: bytes | None
    interaction: Callable[[subprocess.Popen[bytes], Path, float], None] | None
    interrupted: Callable[[int, FrameType | None], None]
    lifecycle_failure: BaseException | None
    lifecycle_sink: Callable[[Path], None] | None
    log_directory: Path
    native_attempt_token: str | None
    native_closure: gate.JsonObject | None
    pending: list[int]
    previous_handlers: dict[int, Callable[[int, FrameType | None], object] | int | None]
    previous_mask: Iterable[int] | None
    primary: BaseException | None
    process: subprocess.Popen[bytes] | None
    raw_closed: bool
    raw_identities: list[tuple[int, int]]
    result: subprocess.CompletedProcess[bytes] | None
    role: MeasurementRole
    runtime_after: gate.JsonObject | None
    runtime_before: gate.JsonObject | None
    runtime_environment: gate.JsonObject | None
    runtime_execution_sink: Callable[[gate.JsonObject], None] | None
    runtime_failure: BaseException | None
    signal_observations: list[str]
    started: float
    stderr_path: Path
    stdout_path: Path


def _prepare_process(job: Measurement) -> None:
    gate.require(os.name == "posix", "POSIX measurement ownership required")
    gate.require(job.role in measurement_limits.MEASUREMENT_LIMITS, "unknown measurement command role")
    gate.require(job.interaction is None or (job.role == "worker" and job.input_bytes is None),
                 "interactive measurement requires worker without fixed input")
    job.log_directory.mkdir(parents=True, exist_ok=True)
    gate.require(not job.log_directory.is_symlink(), "measurement raw directory must not be a symlink")
    job.folder = Path(tempfile.mkdtemp(prefix=f"{job.role}-", dir=job.log_directory))
    job.stdout_path, job.stderr_path = job.folder / "stdout.raw", job.folder / "stderr.raw"
    job.process = None
    job.result = None
    job.primary = None
    job.cleanup_failure = None
    job.cleanup_errors = []
    job.lifecycle_failure = None
    job.started = time.monotonic()
    job.closed = False
    job.raw_closed = False
    job.identity = {}
    job.previous_mask = None
    job.previous_handlers = {}
    job.pending = []
    job.signal_observations = []
    job.raw_identities = []
    job.native_closure = None
    job.cleanup_deadline = None
    job.runtime_before = None
    job.runtime_environment = None
    job.runtime_after = None
    job.runtime_failure = None

    def interrupted(signum: int, frame: FrameType | None) -> None:
        del frame
        job.pending.append(signum)
    job.interrupted = interrupted

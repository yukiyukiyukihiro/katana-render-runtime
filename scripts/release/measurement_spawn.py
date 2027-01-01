from __future__ import annotations
import measurement_limits
import measurement_process
import producer_environment

import os
import signal
import stat
import subprocess
import time
import tempfile
from contextlib import ExitStack
from typing import BinaryIO
import verify_html_performance_evidence as gate

from measurement_process import _close_measurement_group, _signal_interruption
from measurement_state import Measurement
from producer_environment import _worker_environment_projection


def _spawn(job: Measurement) -> None:
    with ExitStack() as stack:
        stdout = stack.enter_context(job.stdout_path.open("xb"))
        stderr = stack.enter_context(job.stderr_path.open("xb"))
        if job.native_attempt_token is not None:
            job.raw_identities = [(os.fstat(handle.fileno()).st_dev, os.fstat(handle.fileno()).st_ino)
                              for handle in (stdout, stderr)]
        stdin: int | BinaryIO = subprocess.DEVNULL
        if job.interaction is not None:
            stdin = subprocess.PIPE
        if job.input_bytes is not None:
            input_file = stack.enter_context(tempfile.TemporaryFile(mode="w+b"))
            input_file.write(job.input_bytes)
            input_file.flush()
            input_file.seek(0)
            gate.require(stat.S_ISREG(os.fstat(input_file.fileno()).st_mode),
                         "measurement input FD must be regular")
            stdin = input_file
        gate.require(stat.S_ISREG(os.fstat(stdout.fileno()).st_mode)
                     and stat.S_ISREG(os.fstat(stderr.fileno()).st_mode), "measurement raw FDs must be regular")
        try:
            # spawn中は例外を保留し、子へblocked signal maskを継承させない。
            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                job.previous_handlers[signum] = signal.signal(signum, job.interrupted)
            popen_env = job.env
            if job.runtime_execution_sink is not None:
                gate.require(job.role == "worker" and bool(job.args) and job.env is not None,
                             "runtime execution requires a worker environment")
                if job.env is None:
                    raise ValueError("runtime execution environment missing")
                popen_env = dict(job.env)
                job.runtime_environment = _worker_environment_projection(popen_env)
                job.runtime_before = producer_environment._worker_runtime_identity(job.args[0])
            job.process = subprocess.Popen(list(job.args), cwd=job.cwd, env=popen_env, stdin=stdin,
                                       stdout=stdout, stderr=stderr, start_new_session=True)
            job.identity = {"pid": job.process.pid, "parentPid": os.getpid(),
                        "sessionId": os.getsid(job.process.pid), "processGroupId": os.getpgid(job.process.pid),
                        "spawnObservedMonotonic": time.monotonic(),
                        "observationLimit": "trusted dedicated session/group; non-atomic PID observations"}
            gate.require(job.identity["sessionId"] == job.process.pid and job.identity["processGroupId"] == job.process.pid,
                         "measurement process ownership differs")
            deadline = job.started + measurement_limits.MEASUREMENT_LIMITS[job.role]
            while True:
                if job.pending:
                    pending_signum = job.pending.pop(0)
                    job.signal_observations.append(f"signal {pending_signum} received while command was active")
                    raise _signal_interruption(pending_signum)
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(list(job.args), measurement_limits.MEASUREMENT_LIMITS[job.role])
                if job.interaction is not None:
                    job.interaction(job.process, job.stdout_path, deadline)
                if measurement_process._measurement_exit(job.process):
                    if job.interaction is not None:
                        job.interaction(job.process, job.stdout_path, deadline)
                    break
                time.sleep(min(0.01, max(0.0, deadline - time.monotonic())))
        except BaseException as error:
            job.primary = error
        finally:
            job.cleanup_deadline = time.monotonic() + measurement_limits.MEASUREMENT_CLEANUP_SECONDS
            if job.process is not None:
                if job.process.stdin is not None:
                    try:
                        job.process.stdin.close()
                    except BaseException as error:
                        job.cleanup_errors.append(error)
                try:
                    job.previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM, signal.SIGHUP})
                except BaseException as error:
                    job.cleanup_errors.append(error)
                try:
                    job.signal_observations.extend(_close_measurement_group(job.process, job.cleanup_deadline))
                    job.closed = True
                except BaseException as error:
                    job.cleanup_errors.append(error)

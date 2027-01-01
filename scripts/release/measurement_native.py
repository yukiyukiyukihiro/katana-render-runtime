from __future__ import annotations
import measurement_command

import io
import subprocess
import time
from pathlib import Path
from typing import Literal, NamedTuple, overload
from collections.abc import Mapping, Sequence
import verify_html_performance_evidence as gate

from measurement_limits import MeasurementRole
from producer_build_identity import _bytes
from producer_environment import _environment_sha256


class NativeCliCommandEvidence(NamedTuple):
    observation: gate.JsonObject
    lifecycle: gate.JsonObject


class WorkerAttemptObservation(NamedTuple):
    record: gate.JsonObject
    result: subprocess.CompletedProcess[bytes] | None
    error: BaseException | None


def observe_native_cli_command(args: Sequence[str], *, role: MeasurementRole,
                               log_directory: Path, cwd: Path, env: Mapping[str, str],
                               attempt_token: str, label: str,
                               check: bool = True) -> NativeCliCommandEvidence:
    """CLI専用producerへ、既存ownerが閉じたraw記録だけを返す。"""
    gate.require(role in ("tool-query", "metadata", "preflight", "build"),
                 "native CLI command role differs")
    gate.require(len(attempt_token) == 64 and all(c in "0123456789abcdef" for c in attempt_token),
                 "native CLI attempt token differs")
    paths: list[Path] = []
    started = time.time_ns()
    result = measurement_command._measurement_command(args, role=role, log_directory=log_directory, cwd=cwd,
                                  env=env, check=check, lifecycle_sink=paths.append,
                                  native_attempt_token=attempt_token)
    ended = time.time_ns()
    gate.require(len(paths) == 1, "native CLI lifecycle must be unique")
    lifecycle_path = paths[0]
    lifecycle = gate._object(gate.read_json(lifecycle_path), "native CLI lifecycle")
    gate.require(lifecycle.get("groupClosed") is True and lifecycle.get("rawFdsClosed") is True
                 and lifecycle.get("failure") is None and lifecycle.get("cleanupFailure") is None
                 and lifecycle.get("exitCode") == result.returncode,
                 "native CLI command closure differs")
    gate.require(not check or result.returncode == 0, "native CLI command failed")
    identity = gate._object(lifecycle["identity"], "native CLI process identity")
    raw = [gate._object(row, "native CLI raw") for row in gate._array(lifecycle["raw"], "raw")]
    pins: list[gate.JsonObject] = []
    for row in raw:
        path = Path(gate._text(row["path"], "native CLI raw path"))
        gate.require(gate.sha256(path) == row["sha256"], "native CLI raw changed")
        pins.append({"path": str(path), "sha256": row["sha256"], "size": path.stat().st_size})
    gate.require(len(pins) == 2 and result.stdout == Path(str(pins[0]["path"])).read_bytes()
                 and result.stderr == Path(str(pins[1]["path"])).read_bytes(), "native CLI raw bytes differ")
    environment = dict(env)
    return NativeCliCommandEvidence({"argv": list(args), "stdout": pins[0], "stderr": pins[1],
        "label": label, "cwd": str(cwd), "attemptToken": attempt_token,
        "environment": environment, "environmentSha256": _environment_sha256(environment),
        "pid": identity["pid"], "actualExit": result.returncode,
        "startedNs": str(started), "endedNs": str(ended),
        "reaped": True, "errors": []},
        {"path": str(lifecycle_path), "sha256": gate.sha256(lifecycle_path),
         "size": lifecycle_path.stat().st_size})


@overload
def command(args: Sequence[str], *, text: Literal[True], cwd: Path | None = None,
            env: Mapping[str, str] | None = None, role: MeasurementRole,
            log_directory: Path) -> str: ...


@overload
def command(args: Sequence[str], *, text: Literal[False] = False, cwd: Path | None = None,
            env: Mapping[str, str] | None = None, role: MeasurementRole,
            log_directory: Path) -> bytes: ...


def command(args: Sequence[str], *, text: bool = False, cwd: Path | None = None,
            env: Mapping[str, str] | None = None, role: MeasurementRole,
            log_directory: Path) -> str | bytes:
    result: object = measurement_command._measurement_command(args, role=role, log_directory=log_directory, cwd=cwd, env=env).stdout
    if text:
        raw = _bytes(result, "command stdout")
        with io.TextIOWrapper(io.BytesIO(raw)) as stream:
            return gate._text(stream.read(), "command stdout")
    if not isinstance(result, bytes):
        raise ValueError("worker stdout must be bytes")
    return result

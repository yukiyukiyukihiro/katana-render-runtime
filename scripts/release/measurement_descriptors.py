from __future__ import annotations
import measurement_limits

import os
import platform
import subprocess
import time
from pathlib import Path
from collections.abc import Mapping
import verify_html_performance_evidence as gate

from measurement_limits import MEASUREMENT_TERM_SECONDS
from measurement_process import _close_measurement_group
from producer_environment import _environment_sha256, _worker_environment_projection


def native_raw_fd_observer_path() -> Path:
    gate.require(platform.system() in ("Darwin", "Linux"), "native raw FD observer platform unsupported")
    path = Path("/usr/sbin/lsof" if platform.system() == "Darwin" else "/usr/bin/lsof").resolve(strict=True)
    gate.require(path.name == "lsof" and path.is_file() and path.stat().st_mode & 0o111 != 0,
                 "native raw FD observer executable unavailable")
    return path


def _writable_raw_holders(raw: bytes, identities: list[tuple[int, int]]) -> list[gate.JsonObject]:
    holders: list[gate.JsonObject] = []
    pid = group = 0
    record: dict[str, str] = {}

    def flush() -> None:
        if record:
            gate.require(all(key in record for key in ("D", "i", "f", "t")), "raw FD observer fields missing")
            pair = (int(record["D"], 16), int(record["i"]))
            gate.require(pair in identities and record["t"] == "REG", "raw FD observer identity differs")
            access = record.get("a", "unknown")
            # lsofのtxtは実行イメージのmappingであり、書込み可能な数値FDではない。
            text_mapping = record["f"] == "txt" and access.strip() == ""
            if access != "r" and not text_mapping:
                holders.append({"pid": pid, "processGroupId": group,
                                "descriptor": record["f"], "access": access})
    for line in raw.decode("ascii").splitlines():
        gate.require(bool(line), "empty raw FD observer field")
        key, value = line[0], line[1:]
        if key == "p":
            flush()
            record = {}
            pid = int(value)
            group = 0
        elif key == "g":
            group = int(value)
        elif key == "f":
            flush()
            record = {"f": value}
        else:
            gate.require(key in ("a", "t", "D", "i") and key not in record, "unknown/duplicate raw FD field")
            record[key] = value
    flush()
    return holders


def _native_raw_fd_closure(paths: tuple[Path, Path], identities: list[tuple[int, int]],
                           cwd: Path | None, env: Mapping[str, str] | None,
                           attempt: str, deadline: float, *,
                           project_environment: bool = False) -> gate.JsonObject:
    if env is None or cwd is None:
        raise ValueError("native observer needs exact cwd/environment")
    environment = dict(env)
    projection = _worker_environment_projection(environment) if project_environment else None
    gate.require([(path.stat().st_dev, path.stat().st_ino) for path in paths] == identities,
                 "native raw file identity changed")
    tool = native_raw_fd_observer_path()
    pin: gate.JsonObject = {"path": str(tool), "sha256": gate.sha256(tool), "size": tool.stat().st_size}
    argv = [str(tool), "-nP", "-FpgfatiD", "--", *(str(path) for path in paths)]
    stdout, stderr = paths[0].parent / "native-fd-stdout.raw", paths[0].parent / "native-fd-stderr.raw"
    process: subprocess.Popen[bytes] | None = None
    closed = False
    started = time.time_ns()
    remaining = deadline - time.monotonic() - 2 * MEASUREMENT_TERM_SECONDS
    gate.require(remaining > 0, "native FD observation cleanup deadline exceeded")
    with stdout.open("xb") as out, stderr.open("xb") as err:
        try:
            process = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=out, stderr=err, start_new_session=True)
            identity: gate.JsonObject = {"pid": process.pid, "parentPid": os.getpid(),
                "sessionId": os.getsid(process.pid), "processGroupId": os.getpgid(process.pid)}
            gate.require(identity["sessionId"] == process.pid == identity["processGroupId"], "native FD observer group differs")
            process.wait(timeout=remaining)
        finally:
            if process is not None:
                _close_measurement_group(process, deadline)
                closed = True
    gate.require(process is not None and closed and process.returncode in (0, 1), "native FD observer failed")
    gate.require(not stderr.read_bytes(), "native FD observer coverage is unknown")
    gate.require({"path": str(tool), "sha256": gate.sha256(tool), "size": tool.stat().st_size} == pin,
                 "native FD observer tool changed")
    gate.require(dict(env) == environment and (projection is None
                 or _worker_environment_projection(environment) == projection),
                 "native FD observer environment changed")
    environment_sha = _environment_sha256(environment)
    return {"schema": "krr-native-raw-fd-closure-v2" if project_environment else "krr-native-raw-fd-closure-v1",
        "toolBefore": pin, "toolAfter": pin,
        "argv": argv, "cwd": str(cwd), "attemptToken": attempt,
        **({"environmentProjection": projection} if project_environment else {"environment": environment}),
        "environmentSha256": environment_sha, "identity": identity,
        "actualExit": process.returncode, "startedNs": str(started), "endedNs": str(time.time_ns()),
        "reaped": True, "groupClosed": True, "rawFdsClosed": out.closed and err.closed,
        "runLimitSeconds": remaining, "cleanupLimitSeconds": measurement_limits.MEASUREMENT_CLEANUP_SECONDS,
        "stdout": {"path": str(stdout), "sha256": gate.sha256(stdout), "size": stdout.stat().st_size},
        "stderr": {"path": str(stderr), "sha256": gate.sha256(stderr), "size": stderr.stat().st_size},
        "rawIdentities": [{"device": dev, "inode": ino} for dev, ino in identities],
        "holders": _writable_raw_holders(stdout.read_bytes(), identities), "descendantClosureProved": False}

from __future__ import annotations
import measurement_limits

import json
import os
import time
import tempfile
from pathlib import Path
import verify_html_performance_evidence as gate
import html_performance_host_load as host_load

from measurement_limits import MAX_WORKER_LOAD
from producer_files import encoded
from producer_input_types import FilePin, Viewport


def await_quiet(batch_deadline: float | None = None) -> host_load.Probe:
    quiet_deadline = time.monotonic() + 900
    while True:
        measurement_limits._require_batch_budget(batch_deadline)
        probe = host_load.start()
        measurement_limits._require_batch_budget(batch_deadline)
        if probe.before <= MAX_WORKER_LOAD:
            return probe
        gate.require(time.monotonic() < quiet_deadline, "quiet load0.25 was not reached")
        sleep_seconds = 5.0
        if batch_deadline is not None:
            sleep_seconds = min(sleep_seconds, max(0.0, batch_deadline - time.monotonic()))
        time.sleep(sleep_seconds)


def worker_attempts_directory(folder: Path, arm: str, pair: int) -> Path:
    gate.require(arm in ("baseline", "candidate"), "unknown performance arm")
    gate.require(pair >= 0, "negative performance pair index")
    return folder / "worker-attempts" / f"{arm}-{pair}"


def worker_sample(stdout: bytes, sample: int, viewport: Viewport) -> gate.JsonObject:
    payload = gate._object(json.loads(stdout, object_pairs_hook=gate.unique_object), "worker sample")
    actual_viewport = gate._object(payload["viewport"], "worker viewport")
    gate.require(gate._integer(payload["sample"], "worker sample id") == sample and actual_viewport == viewport,
                 "worker sample/viewport differs")
    for field in ("width", "height"):
        gate._integer(actual_viewport[field], "worker viewport " + field)
    gate._numeric(actual_viewport["scale"], "worker viewport scale")
    return payload


def write_exclusive(path: Path, value: object) -> FilePin:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp",
                                                  dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return {"path": str(path.resolve()), "sha256": gate.sha256(path)}


def binary_sha_or_none(path: Path) -> str | None:
    try:
        if path.is_symlink() or path.resolve() != path:
            return None
        return gate.sha256(path)
    except (OSError, RuntimeError):
        return None


def worker_started_from_lifecycle(path: Path) -> bool | None:
    try:
        lifecycle = gate._object(gate.read_json(path), "worker lifecycle")
        identity = lifecycle.get("identity")
        if not isinstance(identity, dict):
            return None
        pid = identity.get("pid")
    except (OSError, ValueError):
        return None
    return True if type(pid) is int and pid > 0 else None

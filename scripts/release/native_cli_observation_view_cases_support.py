from __future__ import annotations
import io
import json
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import native_cli_observation_view as view
import native_cli_guard_observation_view as guard_view


def valid_observation() -> dict[str, object]:
    artifact: dict[str, object] = {
        "path": "/tmp/native-cli/stdout.log", "sha256": "a" * 64, "size": 12,
    }
    return {
        "argv": ["tool", "build"], "stdout": artifact, "stderr": dict(artifact),
        "label": "synthetic", "cwd": "/repo", "attemptToken": "b" * 64,
        "environment": {"PATH": "/bin"}, "environmentSha256": "c" * 64,
        "pid": 42, "actualExit": 0, "startedNs": "100", "endedNs": "200",
        "reaped": True, "errors": [],
    }


def cast_guard_cargo(payload: dict[str, object]) -> dict[str, object]:
    cargo = payload["ownedCargo"]
    assert isinstance(cargo, dict)
    return cargo


def valid_guard_observation(secret: str) -> dict[str, object]:
    cargo: dict[str, object] = {
        "argv": [secret], "cwd": secret, "attemptToken": secret,
        "environment": {"SECRET": secret}, "environmentSha256": secret,
        "pid": 42, "parentPid": 41, "sessionId": 40, "processGroupId": 40,
        "spawnObservedMonotonicNs": "80", "startedNs": "100", "endedNs": "200",
        "actualExit": 1, "signal": None, "reaped": True, "rawFdsClosed": True,
        "stdout": {"path": "/tmp/stdout", "sha256": "a" * 64, "size": 12},
        "stderr": None, "errors": [f"RuntimeError: {secret}", f"PrivateError: {secret}"],
    }
    payload: dict[str, object] = {key: {"secret": secret} for key in (
        "request", "sourceManifest", "metadata", "metadataObservation", "expectedPackage",
        "expectedTarget", "cargo", "rustc", "cargoLauncher", "rustcLauncher", "capacityProtection")}
    payload.update({key: None for key in (
        "pinsBefore", "pinsAfter", "capacityBefore", "capacityAfter", "binaryBefore",
        "binaryAfter", "artifact", "buildFinished")})
    payload.update({"schema": guard_view.SCHEMA, "status": "failed", "diagnosticOnly": True,
                    "accepted": False, "attemptToken": secret, "sourceDigest": secret,
                    "scope": secret, "rustupResolutionQueries": [], "guardCodePins": [],
                    "ownedCargo": cargo, "errors": cargo["errors"], "externalGroupClosureRequired": True})
    return payload


def run_view_text(payload: str) -> tuple[int, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / "observation.json"
        source.write_text(payload, encoding="utf-8")
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = view.main([str(source)])
    return result, stdout.getvalue(), stderr.getvalue()


def run_view_symlink(directory: Path) -> tuple[int, str, str]:
    source = directory / "observation.json"
    target = directory / "target.json"
    target.write_text(json.dumps(valid_observation()), encoding="utf-8")
    source.symlink_to(target)
    stdout = io.StringIO()
    stderr = io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        result = view.main([str(source)])
    return result, stdout.getvalue(), stderr.getvalue()

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from moon_probe_inputs import (
    ROOT,
    RUNTIME_UNUSED_LEAF_IDS,
    moon_json_object,
)
from runtime_cas_paths import RUNTIME_CAS_DIAGNOSTIC_TARGET
from runtime_cas_process import _runtime_cas_has_dedicated_task_environment, _runtime_cas_operation_spec


def _runtime_cas_identity_records(payload: dict[str, object]) -> dict[str, dict[str, object]]:
    identities = payload.get("identities")
    if payload.get("schema") != "krr-runtime-script-identities-v1" or not isinstance(identities, list):
        raise RuntimeError("runtime CAS identity set payload schema is invalid")
    records: dict[str, dict[str, object]] = {}
    for value in identities:
        identity = moon_json_object(value)
        name = identity.get("producer")
        if identity.get("schema") != "krr-runtime-script-identity-v2" or not isinstance(name, str):
            raise RuntimeError("runtime CAS identity set member is invalid")
        if name in records:
            raise RuntimeError("runtime CAS identity set producer is duplicated")
        records[name] = identity
    if set(records) != set(RUNTIME_UNUSED_LEAF_IDS):
        raise RuntimeError("runtime CAS identity set producer inventory differs")
    return records


def _runtime_cas_operation_result(path: Path, operation: str) -> dict[str, object]:
    kind, producer = _runtime_cas_operation_spec(operation)
    lines = path.read_bytes().decode("utf-8").splitlines()
    output_prefix = f"{RUNTIME_CAS_DIAGNOSTIC_TARGET} | "
    payloads: list[dict[str, object]] = []
    for line in lines:
        candidate = line.strip()
        if not candidate:
            continue
        if candidate.startswith(output_prefix):
            candidate = candidate.removeprefix(output_prefix).strip()
        elif "|" in candidate and candidate.split("|", 1)[1].lstrip().startswith(
            ('{', '[', '"')
        ):
            raise RuntimeError("runtime CAS operation emitted an unknown JSON prefix")
        elif candidate[0] not in '{["' and candidate not in {
            "true",
            "false",
            "null",
        }:
            continue
        if not candidate:
            raise RuntimeError("runtime CAS operation emitted an empty JSON payload")
        try:
            payload = json.loads(candidate)
        except json.JSONDecodeError as error:
            raise RuntimeError("runtime CAS operation emitted invalid JSON") from error
        if not isinstance(payload, dict):
            raise RuntimeError("runtime CAS operation emitted a non-object JSON value")
        payloads.append(payload)
    if kind == "host-verify":
        if payloads:
            raise RuntimeError("host verification emitted unexpected JSON")
        return {}
    if len(payloads) != 1:
        raise RuntimeError("runtime CAS operation did not emit exactly one JSON object")
    payload = payloads[0]
    if kind == "identity-all":
        _runtime_cas_identity_records(payload)
    elif kind == "identity":
        if (
            payload.get("schema") != "krr-runtime-script-identity-v2"
            or payload.get("producer") != producer
        ):
            raise RuntimeError("runtime CAS identity payload schema is invalid")
    else:
        if (
            payload.get("schema") != "krr-runtime-script-validation-all-v1"
            or payload.get("valid") is not True
        ):
            raise RuntimeError("runtime CAS validation payload schema is invalid")
    return payload


def run_runtime_cas_operation(operation: str) -> int:
    kind, producer = _runtime_cas_operation_spec(operation)
    if not _runtime_cas_has_dedicated_task_environment(os.environ):
        raise RuntimeError("runtime CAS operation requires its dedicated Moon task")
    if kind in {"identity", "identity-all"}:
        command = [
            sys.executable,
            str(ROOT / "scripts/release/runtime_script_identity.py"),
            "--repo",
            str(ROOT),
        ]
        command.extend(["--producer", str(producer)] if kind == "identity" else ["--all"])
    elif kind in {"validate-all", "ensure-all"}:
        command = [
            sys.executable,
            str(ROOT / "scripts/release/runtime_script_cache_cli.py"),
            kind,
            "--repo",
            str(ROOT),
        ]
    else:
        command = [
            "bun",
            str(ROOT / "scripts/runtime-bundles/runtime-rust-facts-host.ts"),
            "verify",
            str(ROOT),
            str(ROOT / "tmp/quality/rust-facts-host/current/receipt.json"),
        ]
    return subprocess.run(command, cwd=ROOT, env=dict(os.environ), check=False).returncode

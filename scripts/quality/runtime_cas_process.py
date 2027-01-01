from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from moon_probe_inputs import (
    MOON_TASK_CONTEXT_VARIABLES,
    ROOT,
    RUNTIME_UNUSED_LEAF_IDS,
    moon_json_object,
)
from runtime_cas_paths import RUNTIME_CAS_DIAGNOSTIC_TARGET, RUNTIME_CAS_FIXED_OPERATIONS
from runtime_cas_files import RuntimeCasObserverRole


def _runtime_cas_logged_process(
    run_dir: Path,
    label: str,
    command: list[str],
    environment: dict[str, str],
    *,
    role: RuntimeCasObserverRole,
    check: bool = True,
) -> tuple[int, Path, dict[str, object]]:
    release_directory = str(ROOT / "scripts/release")
    sys.path.insert(0, release_directory)
    try:
        from produce_html_performance_evidence import observe_native_cli_command
    finally:
        sys.path.remove(release_directory)
    token = hashlib.sha256(
        json.dumps([label, command], separators=(",", ":")).encode()
    ).hexdigest()
    evidence = observe_native_cli_command(
        command,
        role=role,
        log_directory=run_dir / "processes",
        cwd=ROOT,
        env=environment,
        attempt_token=token,
        label=label,
        check=check,
    )
    observation = evidence.observation
    stdout = moon_json_object(observation.get("stdout"))
    stderr = moon_json_object(observation.get("stderr"))
    stdout_path = Path(str(stdout["path"]))
    process_record: dict[str, object] = {
        "argv": observation.get("argv"),
        "actualExit": observation.get("actualExit"),
        "pid": observation.get("pid"),
        "stdout": stdout,
        "stderr": stderr,
        "lifecycle": evidence.lifecycle,
    }
    actual_exit = observation.get("actualExit")
    observed_argv = observation.get("argv")
    if type(actual_exit) is not int or observed_argv != command:
        raise RuntimeError("observed child argv or actual exit differs from invocation")
    return actual_exit, stdout_path, process_record


def _runtime_cas_child_environment(
    environment: Mapping[str, str] | None = None,
) -> dict[str, str]:
    source = os.environ if environment is None else environment
    if any(variable in source for variable in MOON_TASK_CONTEXT_VARIABLES):
        raise RuntimeError("runtime CAS orchestrator must run outside a Moon task")
    child_environment = dict(source)
    for variable in MOON_TASK_CONTEXT_VARIABLES:
        child_environment.pop(variable, None)
    child_environment["MOON_CACHE"] = "read-write"
    child_environment["MOON_CACHE_CAS_VERIFY_INTEGRITY"] = "true"
    child_environment["MOON_EXPERIMENT_CAS_OUTPUTS_CACHE"] = "true"
    return child_environment


def _runtime_cas_operation_spec(operation: str) -> tuple[str, str | None]:
    if operation in RUNTIME_CAS_FIXED_OPERATIONS:
        return operation, None
    prefix = "identity:"
    if operation.startswith(prefix):
        producer = operation.removeprefix(prefix)
        if producer in RUNTIME_UNUSED_LEAF_IDS:
            return "identity", producer
    raise RuntimeError(f"unknown runtime CAS operation: {operation}")


def _runtime_cas_operation_role(operation: str) -> RuntimeCasObserverRole:
    kind, _ = _runtime_cas_operation_spec(operation)
    return "build" if kind == "ensure-all" else "metadata"


def _runtime_cas_has_dedicated_task_environment(environment: Mapping[str, str]) -> bool:
    expected_task_id = RUNTIME_CAS_DIAGNOSTIC_TARGET.partition(":")[2]
    return (
        environment.get("MOON_TARGET") == RUNTIME_CAS_DIAGNOSTIC_TARGET
        and environment.get("MOON_TASK_ID") == expected_task_id
    )

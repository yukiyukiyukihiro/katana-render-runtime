from __future__ import annotations
import runtime_cas_files

import hashlib
import json
from runtime_cas_paths import (
    RUNTIME_CAS_DIAGNOSTIC_TARGET,
    RUNTIME_CAS_OPERATION_ENV,
)
from runtime_cas_process import _runtime_cas_operation_spec
from runtime_cas_process import (
    _runtime_cas_operation_role,
)
from runtime_cas_records import (
    _runtime_cas_operation_result,
)
from runtime_cas_manifest import (
    _runtime_cas_action,
)
from runtime_cas_manifest import (
    _runtime_cas_report_is_fresh,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic

from runtime_cas_events import _logged



def _moon_operation(
    run: RuntimeScriptCasDiagnostic, label: str, operation: str, *, check: bool = True
) -> tuple[int, dict[str, object]]:
    _runtime_cas_operation_spec(operation)
    command = [
        *run.moon_command,
        "run",
        RUNTIME_CAS_DIAGNOSTIC_TARGET,
        "--upstream",
        "none",
        "--no-actions",
        "--summary",
        "detailed",
        "--color=false",
    ]
    operation_environment = dict(run.environment)
    operation_environment[RUNTIME_CAS_OPERATION_ENV] = operation
    exit_code, stdout = _logged(run,
        label,
        command,
        check=check,
        environment=operation_environment,
        role=_runtime_cas_operation_role(operation),
    )
    if exit_code != 0:
        return exit_code, {}
    return exit_code, _runtime_cas_operation_result(stdout, operation)


def _validate_all(run: RuntimeScriptCasDiagnostic, label: str) -> dict[str, object]:
    exit_code, report = run._moon_operation(label, "validate-all", check=False)
    if exit_code != 0:
        run._host_verify_after_validate_failure(label)
        identities = run._identity_set(f"{label}-identity-probe")
        probe = {
            producer: {
                "cacheable": identity.get("cacheable"),
                "missReasons": identity.get("missReasons"),
                "identityPresent": isinstance(identity.get("identitySha256"), str),
                "sourceManifestPresent": isinstance(
                    identity.get("sourceManifestSha256"), str
                ),
                "sourceInputsPresent": isinstance(
                    identity.get("sourceInputsSha256"), str
                ),
            }
            for producer, identity in identities.items()
        }
        run.records.append({"identityProbeAfterValidateFailure": probe})
        raise RuntimeError(
            "all runtime-script receipts must validate before mutation; identity probe: "
            + json.dumps(probe, sort_keys=True, separators=(",", ":"))
        )
    if report.get("valid") is not True:
        raise RuntimeError("runtime-script validate-all did not return a valid result")
    return report


def _moon_run(run: RuntimeScriptCasDiagnostic, label: str) -> dict[str, object]:
    command = [
        *run.moon_command,
        "run",
        run.task,
        # 事前に標準producer chainを検証済みなので、選択leafだけを再実行する。
        "--upstream",
        "none",
        "--no-actions",
        "--summary",
        "detailed",
        "--color=false",
    ]
    report_path = run.cache_root / "runReport.json"
    previous_report_sha256 = hashlib.sha256(runtime_cas_files._runtime_cas_safe_file(report_path)).hexdigest()
    exit_code, _ = _logged(run, label, command, role="build")
    if exit_code != 0:
        raise RuntimeError(f"Moon producer task failed during {label}")
    result = _runtime_cas_action(run.cache_root, run.run_dir, label)
    if not _runtime_cas_report_is_fresh(previous_report_sha256, result):
        raise RuntimeError(f"Moon run report was not refreshed during {label}")
    run.records.append({"label": label, "exit": exit_code, **result})
    return result

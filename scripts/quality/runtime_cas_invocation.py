from __future__ import annotations
import runtime_cas_files

import hashlib
from moon_probe_inputs import (
    moon_json_object,
)
from runtime_cas_manifest import (
    _runtime_cas_action,
    _runtime_cas_has_cached_hydration,
)
from runtime_cas_manifest import (
    _runtime_cas_report_is_fresh,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic

from runtime_cas_events import _logged



def _corrupt_blob_moon_attempt(run: RuntimeScriptCasDiagnostic, corrupted: bytes) -> dict[str, object]:
    command = [
        *run.moon_command,
        "run",
        run.task,
        "--upstream",
        "none",
        "--no-actions",
        "--summary",
        "detailed",
        "--color=false",
    ]
    report_path = run.cache_root / "runReport.json"
    previous_report_sha = hashlib.sha256(runtime_cas_files._runtime_cas_safe_file(report_path)).hexdigest()
    exit_code, _ = _logged(run,
        "moon-corrupt-blob-attempt", command, check=False, role="build"
    )
    result: dict[str, object] = {
        "exit": exit_code,
        "classification": "nonzero_unclassified" if exit_code != 0 else "exit_zero",
    }
    try:
        action = _runtime_cas_action(
            run.cache_root, run.run_dir, "moon-corrupt-blob-attempt"
        )
        report_changed = _runtime_cas_report_is_fresh(previous_report_sha, action)
        result["reportChanged"] = report_changed
        result["sameAction"] = (
            report_changed and action.get("actionHash") == run.action_hash
        )
        result.update(action)
    except (OSError, RuntimeError, ValueError) as error:
        result["classification"] = "run_report_or_output_unavailable"
        result["observationError"] = str(error)
    if exit_code == 0 and result.get("sameAction") is True:
        try:
            receipt = runtime_cas_files._runtime_cas_safe_file(run.receipt)
            nested_action = moon_json_object(result.get("action"))
            hydration_reported = _runtime_cas_has_cached_hydration(
                nested_action.get("operations")
            )
            if receipt == corrupted:
                classification = (
                    "corrupt_blob_hydrated"
                    if hydration_reported
                    else "corrupt_bytes_present_without_hydration_record"
                )
            elif receipt == run.seed_files[run.receipt][0]:
                classification = "original_receipt_present"
            else:
                classification = "different_receipt_present"
            result["classification"] = classification
            result["hydrationReported"] = hydration_reported
            result["corruptBytesMatch"] = receipt == corrupted
        except (OSError, RuntimeError, ValueError) as error:
            result["classification"] = "run_report_or_output_unavailable"
            result["observationError"] = str(error)
    run.records.append({"moonCorruptBlobAttempt": result})
    return result

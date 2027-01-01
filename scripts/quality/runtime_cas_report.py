from __future__ import annotations

import hashlib
import json
import os
from runtime_cas_paths import (
    RUNTIME_CAS_PRODUCER,
    RUNTIME_CAS_TASK,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic

from runtime_cas_repair import _corrupt_and_recover
from runtime_cas_seed import _baseline, _seed_and_restore
from runtime_cas_snapshots import _restore_outputs



def execute(run: RuntimeScriptCasDiagnostic) -> int:
    status = "failed"
    error: str | None = None
    try:
        baseline = _baseline(run)
        identities_before = run._identity_set("identity-before")
        run.records.append(
            {
                "baseline": {
                    "receiptSha256": hashlib.sha256(
                        run.saved_files[run.receipt][0]
                    ).hexdigest(),
                    "junitSha256": hashlib.sha256(
                        run.saved_files[run.junit][0]
                    ).hexdigest(),
                    "selectedIdentitySha256": baseline.get("identitySha256"),
                    "selectedEpoch": baseline.get("epoch"),
                    "identityPinsBefore": run._identity_pins(identities_before),
                }
            }
        )
        cache_record = _seed_and_restore(run)
        corruption = _corrupt_and_recover(run)
        repaired = run._assert_repaired(baseline, identities_before)
        run.records.append(
            {
                "identityPinsBefore": run._identity_pins(identities_before),
                "cache": cache_record,
                "corruption": corruption,
                "repair": repaired,
            }
        )
        run.passed = True
        status = "passed"
    except Exception as exception:
        error = str(exception)
    finally:
        restore_errors: list[str] = []
        outputs_restored = False
        try:
            blob_restored = run._restore_blob()
        except Exception as exception:
            blob_restored = False
            restore_errors.append(f"blob: {exception}")
        try:
            _restore_outputs(run)
            outputs_restored = True
        except Exception as exception:
            restore_errors.append(f"outputs: {exception}")
        try:
            if run.lease_path.exists() or run.lease_path.is_symlink():
                raise RuntimeError("runtime-script producer lease remains active")
        except Exception as exception:
            restore_errors.append(f"lease: {exception}")
        if run.blob_fd is not None:
            os.close(run.blob_fd)
        if not blob_restored or restore_errors:
            status = "failed"
            error = "; ".join(restore_errors) or "selected Moon CAS blob was not restored"
        report = {
            "schema": "krr-runtime-script-moon-cas-diagnostic-v2",
            "status": status,
            "fixtureOnly": False,
            "krrCoverageAchievement": False,
            "producer": RUNTIME_CAS_PRODUCER,
            "task": RUNTIME_CAS_TASK,
            "casConfiguration": {
                "requested": {
                    "verifyIntegrity": run.environment["MOON_CACHE_CAS_VERIFY_INTEGRITY"],
                    "casOutputsCache": run.environment["MOON_EXPERIMENT_CAS_OUTPUTS_CACHE"],
                    "cacheMode": run.environment["MOON_CACHE"],
                },
                "effectiveReadback": "unavailable_from_current_moon_run_report",
            },
            "mutationRationale": (
                "The selected producer receipt is the uniquely owned CAS output used by the "
                "strict KRR validator; its JUnit output remains separately pinned and is "
                "not the corrupted object."
            ),
            "steps": run.records,
            "casBlobRestored": blob_restored,
            "priorOutputsRestored": outputs_restored,
            "restoreErrors": restore_errors,
            "error": error,
        }
        report_path = run.run_dir / "runtime-script-moon-cas-diagnostic.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(report_path)
    return 0 if status == "passed" else 1

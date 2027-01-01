from __future__ import annotations
import runtime_cas_files
import runtime_cas_paths
import runtime_cas_recovery

import hashlib
import json
import os
import stat
from moon_probe_inputs import (
    ROOT,
    moon_json_object,
)
from runtime_cas_paths import (
    RUNTIME_CAS_PRODUCER,
    RUNTIME_CAS_RECEIPT,
)
from runtime_cas_files import _runtime_cas_write_fd
from runtime_cas_recovery import (
    _runtime_cas_outputs_absent,
)
from runtime_cas_recovery import (
    _runtime_cas_probe_acceptance,
    _runtime_cas_repair_input_mode,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic

from runtime_cas_invocation import _corrupt_blob_moon_attempt
from runtime_cas_snapshots import _assert_manifest_unchanged, _capture_repaired_outputs



def _corrupt_and_recover(run: RuntimeScriptCasDiagnostic) -> dict[str, object]:
    if run.blob_fd is None or run.blob_bytes is None:
        raise RuntimeError("selected CAS blob was not pinned")
    corrupt = bytearray(run.blob_bytes)
    if len(corrupt) < 32:
        raise RuntimeError("selected receipt blob is too small to corrupt")
    corrupt[len(corrupt) // 2] ^= 1
    os.lseek(run.blob_fd, 0, os.SEEK_SET)
    os.ftruncate(run.blob_fd, 0)
    _runtime_cas_write_fd(run.blob_fd, bytes(corrupt))
    run._remove_outputs()
    raw_root = ROOT / "tmp/quality/runtime-script-results/raw"
    raw_directories = runtime_cas_recovery._runtime_cas_raw_directories(raw_root)
    moon_attempt = _corrupt_blob_moon_attempt(run, bytes(corrupt))
    outputs_absent = _runtime_cas_outputs_absent(run.outputs)
    producer_logs_unchanged = runtime_cas_recovery._runtime_cas_raw_directories(raw_root) == raw_directories
    probe_acceptance = _runtime_cas_probe_acceptance(
        moon_attempt, outputs_absent, producer_logs_unchanged
    )
    moon_attempt["probeAcceptance"] = probe_acceptance
    moon_attempt["ownedOutputsAbsent"] = outputs_absent
    moon_attempt["producerLogsUnchanged"] = producer_logs_unchanged
    if probe_acceptance == "controlled_failed_closed":
        moon_attempt["classification"] = probe_acceptance
    moon_attempt["repairInputMode"] = _runtime_cas_repair_input_mode(
        moon_attempt, outputs_absent
    )
    if run.lease_path.exists() or run.lease_path.is_symlink():
        raise RuntimeError("selected runtime-script producer lease is unexpectedly active")
    exit_code, repaired = run._moon_operation("ensure-all-repair", "ensure-all")
    if exit_code != 0:
        raise RuntimeError("uncached KRR ensure-all did not repair the corrupted leaf")
    if repaired.get("valid") is not True or type(repaired.get("recovered")) is not bool:
        raise RuntimeError("KRR ensure-all did not return a valid recovery result")
    _assert_manifest_unchanged(run)
    expected_command = runtime_cas_recovery._runtime_cas_expected_command()
    producer_log = runtime_cas_recovery._runtime_cas_new_producer_log(
        raw_root, raw_directories, expected_command
    )
    if run.lease_path.exists() or run.lease_path.is_symlink():
        raise RuntimeError("runtime-script producer lease remained after recovery")
    _capture_repaired_outputs(run)
    if not run._restore_blob():
        raise RuntimeError("original Moon CAS blob was not restored before control")
    run._validate_all("validate-repaired-before-new-seed")
    control = run._verify_repaired_epoch_cache(raw_root)
    _assert_manifest_unchanged(run)
    if probe_acceptance is None:
        raise RuntimeError("corrupted Moon CAS probe was not an accepted classification")
    return {
        "targetOutput": RUNTIME_CAS_RECEIPT,
        "hydratedCorruptSha256": hashlib.sha256(corrupt).hexdigest(),
        "moonAttempt": moon_attempt,
        "recoveryResult": repaired,
        "producerLog": producer_log,
        "repairedEpochCache": control,
        "probeAcceptance": probe_acceptance,
    }


def _assert_repaired(
    run: RuntimeScriptCasDiagnostic, baseline: dict[str, object], identities_before: dict[str, dict[str, object]]
) -> dict[str, object]:
    run._validate_all("validate-after-repair")
    final = moon_json_object(json.loads(runtime_cas_files._runtime_cas_safe_file(run.receipt)))
    repair_baseline = run.seed_report if run.seed_report is not None else baseline
    if (
        final.get("identitySha256") != repair_baseline.get("identitySha256")
        or final.get("epoch") == repair_baseline.get("epoch")
    ):
        raise RuntimeError("repaired receipt did not use a fresh epoch for same inputs")
    for relative in (*runtime_cas_paths.RUNTIME_CAS_OTHER_RECEIPTS, *runtime_cas_paths.RUNTIME_CAS_OTHER_JUNIT):
        path = ROOT / relative
        if (runtime_cas_files._runtime_cas_safe_file(path) != run.saved_files[path][0]
                or stat.S_IMODE(path.lstat().st_mode) != run.saved_files[path][1]):
            raise RuntimeError("ensure-all modified an unrelated producer output")
    for path, (content, _) in run.saved_files.items():
        if (
            path.parent.name == "krr-native-coverage-v1"
            and path.name != f"{RUNTIME_CAS_PRODUCER}.json"
            and runtime_cas_files._runtime_cas_safe_file(path) != content
        ):
            raise RuntimeError("ensure-all modified an unrelated trusted anchor")
    identities_after = run._identity_set("identity-after")
    if run._identity_pins(identities_before) != run._identity_pins(identities_after):
        raise RuntimeError("runtime-script source identity changed during diagnostic")
    return {
        "selectedFreshEpoch": True,
        "unrelatedReceiptsUnchanged": True,
        "sourceIdentitiesUnchanged": True,
        "identityPinsAfter": run._identity_pins(identities_after),
        "receiptSha256": hashlib.sha256(runtime_cas_files._runtime_cas_safe_file(run.receipt)).hexdigest(),
        "junitSha256": hashlib.sha256(runtime_cas_files._runtime_cas_safe_file(run.junit)).hexdigest(),
    }

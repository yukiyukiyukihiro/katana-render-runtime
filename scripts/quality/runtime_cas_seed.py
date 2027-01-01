from __future__ import annotations
import runtime_cas_files

import json
import os
import stat
from moon_probe_inputs import (
    digest,
    moon_json_object,
)
from runtime_cas_paths import (
    RUNTIME_CAS_JUNIT,
    RUNTIME_CAS_PRODUCER,
    RUNTIME_CAS_RECEIPT,
)
from runtime_cas_manifest import (
    _runtime_cas_manifest_blob,
    _runtime_cas_unique_blob_owner,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic

from runtime_cas_snapshots import _snapshot_outputs



def _baseline(run: RuntimeScriptCasDiagnostic) -> dict[str, object]:
    _snapshot_outputs(run)
    run._validate_all("validate-before")
    report = moon_json_object(json.loads(run.saved_files[run.receipt][0]))
    if report.get("producer") != RUNTIME_CAS_PRODUCER:
        raise RuntimeError("selected receipt belongs to another producer")
    reports = report.get("junitReports")
    if not isinstance(reports, list) or len(reports) != 1:
        raise RuntimeError("selected receipt does not contain one JUnit group")
    if moon_json_object(reports[0]).get("path") != RUNTIME_CAS_JUNIT:
        raise RuntimeError("selected receipt points outside its fixed output")
    return report


def _seed_and_restore(run: RuntimeScriptCasDiagnostic) -> dict[str, object]:
    first = run._moon_run("moon-seed")
    run.seed_files = runtime_cas_files._runtime_cas_snapshot_files(run.outputs)
    run.seed_report = moon_json_object(json.loads(run.seed_files[run.receipt][0]))
    second = run._moon_run("moon-same-input-hit")
    if first.get("actionHash") != second.get("actionHash"):
        raise RuntimeError("same-input Moon action hash changed")
    run.action_hash = str(second["actionHash"])
    run._assert_hydrated(second, "same-input")
    if not runtime_cas_files._runtime_cas_files_match_snapshot(run.seed_files):
        raise RuntimeError("successful Moon cache hit changed seeded output bytes")
    third = _manifest_and_blob(run, second["actionHash"])
    run._remove_outputs()
    restored = run._moon_run("moon-deleted-output-hydration")
    if restored.get("actionHash") != run.action_hash:
        raise RuntimeError("deleted-output hydration used another Moon action")
    run._assert_hydrated(restored, "deleted-output")
    if not runtime_cas_files._runtime_cas_files_match_snapshot(run.seed_files):
        raise RuntimeError("Moon did not restore the seeded output bytes")
    return third


def _manifest_and_blob(run: RuntimeScriptCasDiagnostic, action_hash: object) -> dict[str, object]:
    if not isinstance(action_hash, str):
        raise RuntimeError("selected Moon action hash is invalid")
    manifest, blob, content, entry = _runtime_cas_manifest_blob(
        run.cache_root, action_hash, RUNTIME_CAS_RECEIPT
    )
    blob_digest = moon_json_object(entry.get("digest")).get("hash")
    if not isinstance(blob_digest, str):
        raise RuntimeError("selected CAS digest is invalid")
    owners = _runtime_cas_unique_blob_owner(
        run.cache_root, blob_digest, manifest, RUNTIME_CAS_RECEIPT
    )
    manifest_info = manifest.lstat()
    run.manifest_path = manifest
    run.manifest_bytes = runtime_cas_files._runtime_cas_safe_file(manifest)
    run.manifest_mode = stat.S_IMODE(manifest_info.st_mode)
    run.blob_path, run.blob_bytes = blob, content
    info = blob.lstat()
    run.blob_mode = stat.S_IMODE(info.st_mode)
    descriptor = os.open(blob, os.O_RDWR | getattr(os, "O_NOFOLLOW", 0))
    if os.fstat(descriptor).st_ino != info.st_ino:
        os.close(descriptor)
        raise RuntimeError("Moon CAS blob changed while opening")
    run.blob_fd = descriptor
    return {
        "actionHash": action_hash,
        "manifest": str(manifest),
        "manifestSha256": digest(manifest),
        "blob": str(blob),
        "blobSha256": blob_digest,
        "blobOwnerCount": owners,
    }

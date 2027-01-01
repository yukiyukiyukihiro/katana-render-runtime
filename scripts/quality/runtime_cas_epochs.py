from __future__ import annotations
import runtime_cas_files
import runtime_cas_recovery

import hashlib
import json
import os
import stat
from pathlib import Path
from moon_probe_inputs import (
    moon_json_object,
)
from runtime_cas_files import _runtime_cas_write_fd
from runtime_cas_manifest import (
    _runtime_cas_has_verified_seed,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic




def _restore_blob(run: RuntimeScriptCasDiagnostic) -> bool:
    if run.blob_fd is None or run.blob_bytes is None or run.blob_path is None:
        return True
    if run.blob_mode is None:
        raise RuntimeError("selected Moon CAS blob mode was not pinned")
    info = run.blob_path.lstat()
    opened = os.fstat(run.blob_fd)
    if (
        stat.S_ISLNK(info.st_mode)
        or not stat.S_ISREG(info.st_mode)
        or info.st_ino != opened.st_ino
        or info.st_dev != opened.st_dev
    ):
        raise RuntimeError("selected Moon CAS blob was replaced during the diagnostic")
    os.fchmod(run.blob_fd, run.blob_mode)
    os.lseek(run.blob_fd, 0, os.SEEK_SET)
    os.ftruncate(run.blob_fd, 0)
    _runtime_cas_write_fd(run.blob_fd, run.blob_bytes)
    os.lseek(run.blob_fd, 0, os.SEEK_SET)
    restored = os.read(run.blob_fd, len(run.blob_bytes) + 1)
    return (
        hashlib.sha256(restored).hexdigest()
        == hashlib.sha256(run.blob_bytes).hexdigest()
        and stat.S_IMODE(os.fstat(run.blob_fd).st_mode) == run.blob_mode
    )


def _seed_repaired_epoch(
    run: RuntimeScriptCasDiagnostic, raw_root: Path
) -> tuple[str, set[str], dict[Path, tuple[bytes, int]], dict[str, object] | None]:
    repaired = moon_json_object(json.loads(run.repaired_files[run.receipt][0]))
    raw_before = runtime_cas_recovery._runtime_cas_raw_directories(raw_root)
    seed = run._moon_run("moon-repaired-epoch-seed")
    new_hash = seed.get("actionHash")
    if not isinstance(new_hash, str) or new_hash == run.action_hash:
        raise RuntimeError("repaired epoch did not use a new Moon action")
    raw_after = runtime_cas_recovery._runtime_cas_raw_directories(raw_root)
    if not raw_before.issubset(raw_after):
        raise RuntimeError("producer logs disappeared during repaired epoch seed")
    added = raw_after - raw_before
    seed_log = None
    if added:
        seed_log = runtime_cas_recovery._runtime_cas_new_producer_log(
            raw_root, raw_before, runtime_cas_recovery._runtime_cas_expected_command()
        )
    elif not _runtime_cas_has_verified_seed(seed.get("action")):
        run._assert_hydrated(seed, "repaired-epoch-seed")
    run._validate_all("validate-repaired-epoch-seed")
    seeded = runtime_cas_files._runtime_cas_snapshot_files(run.outputs)
    seeded_receipt = moon_json_object(json.loads(seeded[run.receipt][0]))
    if any(seeded_receipt.get(key) != repaired.get(key) for key in ("identitySha256", "epoch")):
        raise RuntimeError("repaired epoch seed changed the validated identity or epoch")
    return new_hash, raw_after, seeded, seed_log


def _verify_repaired_epoch_cache(run: RuntimeScriptCasDiagnostic, raw_root: Path) -> dict[str, object]:
    new_hash, raw_after, seeded, seed_log = _seed_repaired_epoch(run, raw_root)
    for label in ("moon-repaired-epoch-hit", "moon-repaired-epoch-restore"):
        if label.endswith("restore"):
            run._remove_outputs()
        action = run._moon_run(label)
        if action.get("actionHash") != new_hash:
            raise RuntimeError("repaired epoch cache action changed")
        run._assert_hydrated(action, label)
        if not runtime_cas_files._runtime_cas_files_match_snapshot(seeded):
            raise RuntimeError("repaired epoch cache output differs from its seed")
        if runtime_cas_recovery._runtime_cas_raw_directories(raw_root) != raw_after:
            raise RuntimeError("repaired epoch cache hit created a producer log")
        run._validate_all(f"validate-{label}")
    return {
        "actionHash": new_hash,
        "seedProducerLog": seed_log,
        "receiptSha256": hashlib.sha256(seeded[run.receipt][0]).hexdigest(),
        "junitSha256": hashlib.sha256(seeded[run.junit][0]).hexdigest(),
        "hitAndRestoreValidated": True,
    }

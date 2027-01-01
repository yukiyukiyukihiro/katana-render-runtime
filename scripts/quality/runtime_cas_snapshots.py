from __future__ import annotations
import runtime_cas_files
import runtime_cas_paths

import stat
from moon_probe_inputs import (
    ROOT,
    RUNTIME_UNUSED_LEAF_IDS,
)
from runtime_cas_paths import (
    RUNTIME_CAS_PRODUCER,
    RUNTIME_CAS_RECEIPT,
)
from runtime_cas_files import (
    _runtime_cas_restore_entries,
)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic




def _snapshot_outputs(run: RuntimeScriptCasDiagnostic) -> None:
    if run.lease_path.exists() or run.lease_path.is_symlink():
        raise RuntimeError("selected runtime-script producer is already active")
    git_dir = ROOT / ".git"
    metadata = git_dir.lstat()
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
        raise RuntimeError("runtime CAS diagnostic requires the canonical Git directory")
    anchor_dir = git_dir / "krr-native-coverage-v1"
    for relative in (*runtime_cas_paths.RUNTIME_CAS_OTHER_RECEIPTS, *runtime_cas_paths.RUNTIME_CAS_OTHER_JUNIT, RUNTIME_CAS_RECEIPT):
        path = ROOT / relative
        info = path.lstat()
        run.saved_files[path] = (runtime_cas_files._runtime_cas_safe_file(path), stat.S_IMODE(info.st_mode))
    run.saved_files[run.junit] = (
        runtime_cas_files._runtime_cas_safe_file(run.junit),
        stat.S_IMODE(run.junit.lstat().st_mode),
    )
    for producer in RUNTIME_UNUSED_LEAF_IDS:
        path = anchor_dir / f"{producer}.json"
        info = path.lstat()
        run.saved_files[path] = (runtime_cas_files._runtime_cas_safe_file(path), stat.S_IMODE(info.st_mode))


def _capture_repaired_outputs(run: RuntimeScriptCasDiagnostic) -> None:
    run.repaired_files = {
        path: (runtime_cas_files._runtime_cas_safe_file(path), stat.S_IMODE(path.lstat().st_mode))
        for path in run.outputs
    }


def _assert_manifest_unchanged(run: RuntimeScriptCasDiagnostic) -> None:
    if run.manifest_path is None or run.manifest_bytes is None or run.manifest_mode is None:
        raise RuntimeError("selected Moon CAS manifest was not pinned")
    if (
        runtime_cas_files._runtime_cas_safe_file(run.manifest_path) != run.manifest_bytes
        or stat.S_IMODE(run.manifest_path.lstat().st_mode) != run.manifest_mode
    ):
        raise RuntimeError("selected Moon CAS manifest changed during the diagnostic")


def _restore_outputs(run: RuntimeScriptCasDiagnostic) -> None:
    selected = {
        path: snapshot
        for path, snapshot in run.saved_files.items()
        if path in run.outputs or path.name == f"{RUNTIME_CAS_PRODUCER}.json"
    }
    restored = _runtime_cas_restore_entries(selected)
    if len(restored) != 3:
        raise RuntimeError("runtime-script diagnostic did not restore its three owned outputs")

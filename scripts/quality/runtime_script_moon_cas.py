"""Run the scoped KRR runtime-script Moon CAS diagnostic under exclusive ownership."""
from __future__ import annotations

from pathlib import Path
from moon_probe_inputs import (
    ROOT,
    moon_json_object,
)
from runtime_cas_paths import (
    RUNTIME_CAS_JUNIT,
    RUNTIME_CAS_PRODUCER,
    RUNTIME_CAS_RECEIPT,
    RUNTIME_CAS_TASK,
)
from runtime_cas_paths import (
    ASSESSMENT as ASSESSMENT,
    RUNTIME_CAS_DIAGNOSTIC_TARGET as RUNTIME_CAS_DIAGNOSTIC_TARGET,
    RUNTIME_CAS_OPERATION_ENV as RUNTIME_CAS_OPERATION_ENV,
)
from runtime_cas_files import (
    _runtime_cas_files_match_snapshot as _runtime_cas_files_match_snapshot,
    _runtime_cas_restore_entries as _runtime_cas_restore_entries,
    _runtime_cas_snapshot_files as _runtime_cas_snapshot_files,
)
from runtime_cas_process import (
    _runtime_cas_child_environment as _runtime_cas_child_environment,
    _runtime_cas_has_dedicated_task_environment as _runtime_cas_has_dedicated_task_environment,
    _runtime_cas_operation_role as _runtime_cas_operation_role,
)
from runtime_cas_records import _runtime_cas_identity_records
from runtime_cas_records import (
    _runtime_cas_operation_result as _runtime_cas_operation_result,
    run_runtime_cas_operation as run_runtime_cas_operation,
)
from runtime_cas_manifest import (
    _runtime_cas_has_cached_hydration,
)
from runtime_cas_manifest import (
    _runtime_cas_has_verified_seed as _runtime_cas_has_verified_seed,
    _runtime_cas_report_is_fresh as _runtime_cas_report_is_fresh,
)
from runtime_cas_recovery import (
    _runtime_cas_controlled_failed_closed as _runtime_cas_controlled_failed_closed,
    _runtime_cas_probe_acceptance as _runtime_cas_probe_acceptance,
    _runtime_cas_repair_input_mode as _runtime_cas_repair_input_mode,
)


from runtime_cas_commands import _moon_operation, _moon_run, _validate_all
from runtime_cas_epochs import _restore_blob, _verify_repaired_epoch_cache
from runtime_cas_repair import _assert_repaired
from runtime_cas_report import execute

class RuntimeScriptCasDiagnostic:
    """Probe one real KRR producer against Moon's local output CAS."""

    def __init__(self, moon_command: list[str], run_dir: Path) -> None:
        self.moon_command = moon_command
        self.run_dir = run_dir
        self.environment = _runtime_cas_child_environment()
        self.cache_root = ROOT / ".moon/cache"
        self.task = RUNTIME_CAS_TASK
        self.receipt = ROOT / RUNTIME_CAS_RECEIPT
        self.junit = ROOT / RUNTIME_CAS_JUNIT
        self.outputs = (self.receipt, self.junit)
        self.records: list[dict[str, object]] = []
        self.saved_files: dict[Path, tuple[bytes, int]] = {}
        self.seed_files: dict[Path, tuple[bytes, int]] = {}
        self.seed_report: dict[str, object] | None = None
        self.blob_path: Path | None = None
        self.blob_bytes: bytes | None = None
        self.blob_fd: int | None = None
        self.manifest_path: Path | None = None
        self.manifest_bytes: bytes | None = None
        self.manifest_mode: int | None = None
        self.blob_mode: int | None = None
        self.repaired_files: dict[Path, tuple[bytes, int]] = {}
        self.action_hash: str | None = None
        self.passed = False
        self.lease_path = (
            ROOT / "tmp/quality/runtime-script-results" / f".{RUNTIME_CAS_PRODUCER}.lease"
        )

    def _moon_operation(
        self, label: str, operation: str, *, check: bool = True
    ) -> tuple[int, dict[str, object]]:
        return _moon_operation(self, label, operation, check=check)

    def _identity_set(self, label: str) -> dict[str, dict[str, object]]:
        exit_code, report = self._moon_operation(label, "identity-all")
        if exit_code != 0:
            raise RuntimeError("identity collection failed for fixed producers")
        return _runtime_cas_identity_records(report)

    def _identity_operation(self, label: str, producer: str) -> dict[str, object]:
        exit_code, report = self._moon_operation(label, f"identity:{producer}")
        if exit_code != 0:
            raise RuntimeError(f"identity collection failed for {producer}")
        return report

    @staticmethod
    def _identity_pins(
        identities: dict[str, dict[str, object]],
    ) -> dict[str, dict[str, object]]:
        fields = (
            "sourceManifestSha256",
            "sourceInputsSha256",
            "recipeSha256",
            "toolEnvironmentSha256",
            "inputSha256",
            "identitySha256",
        )
        return {
            producer: {field: identity.get(field) for field in fields}
            for producer, identity in identities.items()
        }

    def _validate_all(self, label: str) -> dict[str, object]:
        return _validate_all(self, label)

    def _host_verify_after_validate_failure(self, label: str) -> None:
        exit_code, _ = self._moon_operation(
            f"{label}-host-verify", "host-verify", check=False
        )
        self.records.append({"hostVerifyAfterValidateFailure": {"actualExit": exit_code}})

    def _moon_run(self, label: str) -> dict[str, object]:
        return _moon_run(self, label)

    def _assert_hydrated(self, action: dict[str, object], label: str) -> None:
        nested_action = moon_json_object(action.get("action"))
        if not _runtime_cas_has_cached_hydration(nested_action.get("operations")):
            raise RuntimeError(f"Moon did not report cached output hydration: {label}")

    def _remove_outputs(self) -> None:
        for path in self.outputs:
            if path.is_symlink() or not path.is_file():
                raise RuntimeError("selected producer output changed before removal")
            path.unlink()

    def _restore_blob(self) -> bool:
        return _restore_blob(self)

    def _verify_repaired_epoch_cache(self, raw_root: Path) -> dict[str, object]:
        return _verify_repaired_epoch_cache(self, raw_root)

    def _assert_repaired(
        self, baseline: dict[str, object], identities_before: dict[str, dict[str, object]]
    ) -> dict[str, object]:
        return _assert_repaired(self, baseline, identities_before)

    def execute(self) -> int:
        return execute(self)

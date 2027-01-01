from __future__ import annotations
import json
from contextlib import contextmanager
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple
from unittest.mock import MagicMock, patch
from runtime_script_moon_cas import (
    RuntimeScriptCasDiagnostic,
)


class EpochMocks(NamedTuple):
    moon: MagicMock
    hydrated: MagicMock
    validate: MagicMock
    remove: MagicMock
    log: MagicMock

def epoch_fixture() -> tuple[RuntimeScriptCasDiagnostic, dict[Path, tuple[bytes, int]]]:
    diagnostic = RuntimeScriptCasDiagnostic.__new__(RuntimeScriptCasDiagnostic)
    diagnostic.receipt = Path("/fixture/receipt.json")
    diagnostic.junit = Path("/fixture/result.xml")
    diagnostic.outputs = (diagnostic.receipt, diagnostic.junit)
    receipt = json.dumps({"identitySha256": "identity", "epoch": "new"}).encode()
    snapshot = {diagnostic.receipt: (receipt, 0o600), diagnostic.junit: (b"junit", 0o600)}
    diagnostic.repaired_files = dict(snapshot)
    diagnostic.action_hash = "old-action"
    return diagnostic, snapshot

@contextmanager
def epoch_patches(
    diagnostic: RuntimeScriptCasDiagnostic,
    snapshot: dict[Path, tuple[bytes, int]],
    actions: list[dict[str, object]],
    inventories: list[set[str]],
) -> Iterator[EpochMocks]:
    # 状態遷移の単体検証であり、実Moon/CASの動作証跡には使わない。
    with (
        patch.object(diagnostic, "_moon_run", side_effect=actions) as moon,
        patch.object(diagnostic, "_assert_hydrated") as hydrated,
        patch.object(diagnostic, "_validate_all") as validate,
        patch.object(diagnostic, "_remove_outputs") as remove,
        patch("runtime_cas_recovery._runtime_cas_raw_directories", side_effect=inventories),
        patch("runtime_cas_files._runtime_cas_snapshot_files", return_value=snapshot),
        patch("runtime_cas_files._runtime_cas_files_match_snapshot", return_value=True),
        patch("runtime_cas_recovery._runtime_cas_expected_command", return_value=["bun"]),
        patch("runtime_cas_recovery._runtime_cas_new_producer_log", return_value={"pin": "seed"}) as log,
    ):
        yield EpochMocks(moon, hydrated, validate, remove, log)

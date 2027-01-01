from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from moon_probe_execution import (
    assert_source_fixture_unchanged,
    events,
)
from moon_probe_fixture import (
    MoonFixture,
)


def check_hydration(
    ctx: MoonFixture, blob_path: Path, blob_bytes: bytes, output_path: Path,
    baseline_output: bytes, cache_root: Path,
) -> dict[str, object]:
    corrupted_bytes = bytearray(blob_bytes)
    assert len(corrupted_bytes) > 16, "CAS output blob is too small to corrupt"
    corrupted_bytes[len(corrupted_bytes) // 2] ^= 1
    before_corrupt_run_events = events(ctx, "unit")
    corrupt_command = [
        *ctx.moon_command,
        "run",
        "fixture:unit",
        "--no-actions",
        "--summary",
        "detailed",
        "--color=false",
    ]
    output_path.unlink()
    blob_path.write_bytes(corrupted_bytes)
    try:
        corrupt_run = subprocess.run(
            corrupt_command,
            cwd=ctx.fixture_root,
            env=ctx.environment,
            text=True,
            capture_output=True,
            check=False,
        )
        assert_source_fixture_unchanged(ctx)
        corrupt_log = ctx.run_dir / "cas-corrupt-hydration.log"
        corrupt_log.write_text(corrupt_run.stdout + corrupt_run.stderr)
        after_corrupt_run_events = events(ctx, "unit")
        corrupt_output = output_path.read_bytes() if output_path.is_file() else None
        corrupted_blob_after_run_sha256 = hashlib.sha256(
            blob_path.read_bytes()
        ).hexdigest()
        corrupt_report = json.loads((cache_root / "runReport.json").read_text())
        corrupt_unit_action = next(
            action
            for action in corrupt_report["actions"]
            if action.get("node", {}).get("params", {}).get("target")
            == "fixture:unit"
        )
        corrupt_action_hash = next(
            operation["meta"]["hash"]
            for operation in corrupt_unit_action["operations"]
            if operation.get("meta", {}).get("type") == "hash-generation"
        )
        corrupt_hydration_status = next(
            operation.get("status")
            for operation in corrupt_unit_action["operations"]
            if operation.get("meta", {}).get("type") == "output-hydration"
        )
    finally:
        blob_path.write_bytes(blob_bytes)
    if corrupt_run.returncode == 0:
        corruption_rejected = (
            corrupt_output == baseline_output
            and after_corrupt_run_events == before_corrupt_run_events + 1
        )
        corrupt_behavior = (
            "integrity failure triggered task rerun and correct output"
            if corruption_rejected
            else "Moon returned a cache hit without restoring expected bytes"
        )
    else:
        corruption_rejected = (
            corrupt_output is None or corrupt_output == baseline_output
        )
        corrupt_behavior = "corrupt CAS hydration failed closed"
    return {
        "corrupt_cas_hydration": corrupt_behavior,
        "corrupt_hydration_exit": corrupt_run.returncode,
        "corrupt_hydration_log": str(corrupt_log),
        "corrupted_blob_sha256": hashlib.sha256(corrupted_bytes).hexdigest(),
        "corrupted_blob_after_hydration_sha256": corrupted_blob_after_run_sha256,
        "corrupt_hydration_action_hash": corrupt_action_hash,
        "corrupt_hydration_status": corrupt_hydration_status,
        "expected_output_sha256": hashlib.sha256(baseline_output).hexdigest(),
        "actual_corrupt_output_sha256": (
            hashlib.sha256(corrupt_output).hexdigest()
            if corrupt_output is not None
            else None
        ),
        "corrupt_task_event_delta": after_corrupt_run_events
        - before_corrupt_run_events,
        "corruption_rejected": corruption_rejected,
        "blob_restored": hashlib.sha256(blob_path.read_bytes()).hexdigest()
        == hashlib.sha256(blob_bytes).hexdigest(),
    }

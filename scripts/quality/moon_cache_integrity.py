from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from moon_cache_hydration import (
    check_hydration,
)
from moon_probe_execution import (
    events,
    invoke,
)
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_inputs import (
    ROOT,
    digest,
)
from moon_probe_tasks import (
    settings,
)


def run_cas_integrity_contract(ctx: MoonFixture) -> dict[str, object]:
    workspace_path = ctx.fixture_root / ".moon/workspace.yml"
    workspace_config = json.loads(workspace_path.read_text())
    workspace_config["cache"] = {"cas": {"verifyIntegrity": True}}
    workspace_config["experiments"] = {"casOutputsCache": True}
    workspace_path.write_text(json.dumps(workspace_config))
    settings(ctx, "cas-integrity", cas_integrity=True)

    version = subprocess.check_output(
        [*ctx.moon_command, "--version"], cwd=ctx.fixture_root, env=ctx.environment, text=True
    ).strip()
    resolved_binary = subprocess.check_output(
        [
            str(ctx.bun),
            "-e",
            "process.stdout.write(require('@moonrepo/cli/utils').findMoonExe())",
        ],
        cwd=ROOT,
        env=ctx.environment,
        text=True,
    ).strip()
    binary_path = Path(resolved_binary).resolve(strict=True)
    cli_dir = ROOT / "node_modules/@moonrepo/cli"
    cli_inputs = {
        name: digest(cli_dir / name)
        for name in ("package.json", "moon.js", "utils.js")
    }
    output_path = ctx.fixture_root / ".outputs/unit.json"
    cache_root = ctx.fixture_root / ".moon/cache"
    event_start = events(ctx, "unit")

    invoke(ctx, "cas-first", "unit")
    first_output = output_path.read_bytes()
    first_event_count = events(ctx, "unit")
    assert first_event_count == event_start + 1, (
        "First CAS invocation did not execute"
    )
    run_report = json.loads((cache_root / "runReport.json").read_text())
    unit_action = next(
        action
        for action in run_report["actions"]
        if action.get("node", {}).get("params", {}).get("target") == "fixture:unit"
    )
    action_hash = next(
        operation["meta"]["hash"]
        for operation in unit_action["operations"]
        if operation.get("meta", {}).get("type") == "hash-generation"
    )
    manifest_path = cache_root / "manifests" / action_hash[:2] / action_hash[2:]
    manifest = json.loads(manifest_path.read_text())
    unit_entry = next(
        file_entry
        for file_entry in manifest["files"]
        if file_entry.get("path") == ".outputs/unit.json"
    )
    blob_digest = unit_entry["digest"]["hash"]
    blob_path = cache_root / "blobs" / blob_digest[:2] / blob_digest[2:]
    blob_bytes = blob_path.read_bytes()
    assert len(blob_bytes) == unit_entry["digest"]["size"]
    assert hashlib.sha256(blob_bytes).hexdigest() == blob_digest
    assert blob_bytes == first_output, (
        "Moon CAS blob does not match the output manifest"
    )

    invoke(ctx, "cas-same-input", "unit")
    assert events(ctx, "unit") == first_event_count, (
        "Same-input task did not hit the cache"
    )
    assert output_path.read_bytes() == first_output, (
        "Same-input hit changed task output"
    )
    same_input_report = json.loads((cache_root / "runReport.json").read_text())
    same_input_unit = next(
        action
        for action in same_input_report["actions"]
        if action.get("node", {}).get("params", {}).get("target") == "fixture:unit"
    )
    assert any(
        operation.get("meta", {}).get("type") == "output-hydration"
        and operation.get("status") == "cached"
        for operation in same_input_unit["operations"]
    ), "CAS hit did not record successful output hydration"

    output_path.unlink()
    invoke(ctx, "cas-output-restoration", "unit")
    baseline_output = output_path.read_bytes()
    assert baseline_output == first_output, (
        "Deleted output was not restored from CAS"
    )
    assert events(ctx, "unit") == first_event_count, "Output restoration reran the task"

    ctx.config["revision"] = "cas-input-changed"
    ctx.config_path.write_text(json.dumps(ctx.config))
    invoke(ctx, "cas-changed-input", "unit")
    assert events(ctx, "unit") == first_event_count + 1, (
        "Changed input reused stale task output"
    )
    ctx.config["revision"] = "baseline"
    ctx.config_path.write_text(json.dumps(ctx.config))
    settings(ctx, "cas-integrity", cas_integrity=True)
    invoke(ctx, "cas-baseline-restoration", "unit")
    assert output_path.read_bytes() == baseline_output, (
        "Baseline CAS entry did not restore"
    )

    observation = check_hydration(ctx, blob_path, blob_bytes, output_path, baseline_output, cache_root)
    return {
        "moon_version": version,
        "moon_command": ctx.moon_command,
        "moon_binary": {
            "path": str(binary_path),
            "sha256": digest(binary_path),
            "size_bytes": binary_path.stat().st_size,
        },
        "bun": {
            "path": str(ctx.bun),
            "sha256": digest(ctx.bun),
            "version": subprocess.check_output(
                [str(ctx.bun), "--version"], text=True
            ).strip(),
        },
        "moon_cli_inputs_sha256": cli_inputs,
        "workspace_config_sha256": digest(workspace_path),
        "task_config_sha256": digest(ctx.fixture_root / "moon.yml"),
        "cas_configuration": {
            "verify_integrity": workspace_config["cache"]["cas"]["verifyIntegrity"],
            "outputs_cache": workspace_config["experiments"]["casOutputsCache"],
            "environment_override_present": "MOON_CACHE_CAS_VERIFY_INTEGRITY"
            in ctx.environment,
            "outputs_environment_override_present": "MOON_EXPERIMENT_CAS_OUTPUTS_CACHE"
            in ctx.environment,
        },
        "cache_observations": {
            "same_input_hit": True,
            "changed_input_rerun": True,
            "deleted_output_hydrated": True,
            **observation,
            "output_manifest": str(manifest_path),
            "task_hash": action_hash,
            "output_manifest_sha256": digest(manifest_path),
            "output_blob": str(blob_path),
            "output_blob_sha256": blob_digest,
        },
    }

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from moon_probe_inputs import (
    DirectInputRunRecord,
    digest,
    moon_json_object,
)


def direct_input_run_record(
    workspace_dir: Path,
    evidence_dir: Path,
    label: str,
    completed: subprocess.CompletedProcess[str],
    executions: Path,
    duration_ms: int,
) -> DirectInputRunRecord:
    log = evidence_dir / f"{label}.log"
    log.write_text(completed.stdout + completed.stderr)
    report_path = evidence_dir / f"{label}.runReport.json"
    shutil.copyfile(workspace_dir / ".moon/cache/runReport.json", report_path)
    report = moon_json_object(json.loads(report_path.read_text()))
    assert completed.returncode == 0 and report.get("status") == "completed", (
        f"{label}: Moon did not complete successfully; see {log}"
    )
    context = moon_json_object(report.get("context"))
    states = moon_json_object(context.get("targetStates"))
    target = moon_json_object(states.get("probe:hash-probe"))
    task_hash = target.get("hash")
    assert isinstance(task_hash, str) and re.fullmatch(r"[0-9a-f]{64}", task_hash), (
        f"{label}: genuine Moon full task hash missing"
    )
    assert target.get("state") == "passed", f"{label}: Moon target did not pass"
    actions = report.get("actions")
    assert isinstance(actions, list), f"{label}: Moon actions missing"
    matched = [
        moon_json_object(item)
        for item in actions
        if moon_json_object(item).get("label") == "RunTask(probe:hash-probe)"
    ]
    assert len(matched) == 1, f"{label}: expected exactly one Moon target action"
    action = matched[0]
    action_status = action.get("status")
    assert isinstance(action_status, str) and action_status in {"passed", "cached"}, (
        f"{label}: Moon action did not pass or reuse success"
    )
    operations = action.get("operations")
    assert isinstance(operations, list), f"{label}: Moon operations missing"
    generated_hashes = []
    for raw in operations:
        operation = moon_json_object(raw)
        meta = moon_json_object(operation.get("meta"))
        if meta.get("type") == "hash-generation":
            assert operation.get("status") == "passed", (
                f"{label}: hash generation failed"
            )
            generated_hashes.append(meta.get("hash"))
    assert generated_hashes == [task_hash], (
        f"{label}: generated hash differs from target"
    )
    manifest_path = evidence_dir / f"{label}.hashManifest.json"
    shutil.copyfile(
        workspace_dir / ".moon/cache/blobs" / task_hash[:2] / task_hash[2:],
        manifest_path,
    )
    manifest: object = json.loads(manifest_path.read_text())
    assert isinstance(manifest, list) and len(manifest) == 1, (
        f"{label}: expected one genuine Moon hash manifest"
    )
    inputs = moon_json_object(moon_json_object(manifest[0]).get("inputs"))
    required = {
        ".moon/workspace.yml",
        "moon.yml",
        "source.txt",
        "scripts/tmp/managed.txt",
        "scripts/.moon/cache/managed.txt",
        "docs/coverage-policy.md",
    }
    assert required <= set(inputs), f"{label}: managed inputs escaped Moon hashing"
    assert "docs/quality-gate-improvement-tasks.md" not in inputs, (
        f"{label}: human progress ledger entered execution inputs"
    )
    excluded = (
        "tmp/",
        ".moon/cache/",
        "target/",
        "crates/katana-render-runtime/target/",
        "tests/fixtures/quality-cache/.moon/cache/",
        "tests/fixtures/quality-cache/.outputs/",
    )
    assert not any(
        name.startswith(excluded)
        or any(
            f"/{cache}/" in f"/{name}"
            for cache in (".ruff_cache", ".mypy_cache", ".pytest_cache", "__pycache__")
        )
        for name in inputs
    ), f"{label}: generated inputs entered Moon hashing"
    count = len(executions.read_text().splitlines()) if executions.exists() else 0
    return {
        "label": label,
        "status": "completed",
        "actionStatuses": [action_status],
        "target_state": "passed",
        "exit_code": completed.returncode,
        "hash_prefix": task_hash[:8],
        "hash": task_hash,
        "execution_count": count,
        "duration_ms": duration_ms,
        "log": str(log),
        "log_sha256": digest(log),
        "report": str(report_path),
        "report_sha256": digest(report_path),
        "hash_manifest": str(manifest_path),
        "hash_manifest_sha256": digest(manifest_path),
        "input_paths": sorted(inputs),
    }

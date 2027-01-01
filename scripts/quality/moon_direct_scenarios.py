from __future__ import annotations

import json
import subprocess
import time
from moon_direct_workspace import (
    prepare_direct_workspace,
)
from moon_probe_binding import (
    production_task_input_binding,
)
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_inputs import (
    DIRECT_INPUTS,
    DirectInputRunRecord,
)
from moon_probe_report import (
    direct_input_run_record,
)


def verify_direct_input_contract(ctx: MoonFixture) -> dict[str, object]:
    production_binding = production_task_input_binding(
        ctx.bun, ctx.moon_command, ctx.direct_run_dir
    )
    files = prepare_direct_workspace(ctx)

    def run(label: str) -> DirectInputRunRecord:
        started = time.monotonic_ns()
        direct_completed = subprocess.run(
            [
                *ctx.moon_command,
                "run",
                "probe:hash-probe",
                "--no-actions",
                "--summary",
                "detailed",
                "--output-style",
                "hash",
                "--color=false",
            ],
            cwd=files.workspace_dir,
            env={**ctx.environment, "PWD": str(files.workspace_dir)},
            text=True,
            capture_output=True,
            check=False,
        )
        record = direct_input_run_record(
            files.workspace_dir,
            ctx.direct_run_dir,
            label,
            direct_completed,
            files.executions,
            (time.monotonic_ns() - started) // 1_000_000,
        )
        ctx.results.append({"label": f"direct-input-{label}", **record})
        return record

    baseline = run("baseline")
    nochange = run("nochange")
    files.root_tmp.write_text("root tmp changed\n")
    ignored = run("root-tmp-only-change")
    for label, generated_path in files.generated_inputs.items():
        generated_path.write_text(f"changed {label}\n")
    generated_ignored = run("generated-paths-only-change")
    files.ledger.write_text("updated human progress\n")
    ledger_ignored = run("progress-ledger-only-change")
    files.policy_document.write_text("updated policy\n")
    document_changed = run("other-document-change")
    source = files.workspace_dir / "source.txt"
    source.write_text("changed root source\n")
    source_changed = run("root-source-change")
    files.managed_tmp.write_text("changed managed scripts tmp\n")
    managed_changed = run("managed-scripts-tmp-change")
    generated_cache = files.workspace_dir / ".moon/cache/explicit-generated.txt"
    generated_cache.write_text("changed generated Moon cache\n")
    cache_changed = run("root-moon-cache-only-change")
    workspace_config = files.workspace_dir / ".moon/workspace.yml"
    workspace_config.write_text(
        json.dumps(json.loads(workspace_config.read_text()), indent=2) + "\n"
    )
    config_changed = run("workspace-config-byte-change")
    files.managed_cache.write_text("changed managed nested Moon cache\n")
    nested_cache_changed = run("managed-nested-moon-cache-change")
    failures: list[str] = []
    if baseline["execution_count"] != 1:
        failures.append("Baseline task did not execute exactly once")
    if (
        nochange["hash"] != baseline["hash"]
        or nochange["execution_count"] != baseline["execution_count"]
    ):
        failures.append("No-change inputs missed the real Moon cache")
    if (
        ignored["hash"] != baseline["hash"]
        or ignored["execution_count"] != baseline["execution_count"]
    ):
        failures.append("Root tmp change affected direct inputs")
    if (
        generated_ignored["hash"] != ignored["hash"]
        or generated_ignored["execution_count"] != ignored["execution_count"]
    ):
        failures.append(
            "Generated target/tool-cache changes affected direct inputs"
        )
    if (
        ledger_ignored["hash"] != generated_ignored["hash"]
        or ledger_ignored["execution_count"] != generated_ignored["execution_count"]
    ):
        failures.append("Human progress ledger invalidated task")
    if (
        document_changed["hash"] == ledger_ignored["hash"]
        or document_changed["execution_count"] != ledger_ignored["execution_count"] + 1
    ):
        failures.append("Other document change did not invalidate task")
    if (
        source_changed["hash"] == document_changed["hash"]
        or source_changed["execution_count"]
        != document_changed["execution_count"] + 1
    ):
        failures.append("Root source change did not invalidate task")
    if (
        managed_changed["hash"] == source_changed["hash"]
        or managed_changed["execution_count"]
        != source_changed["execution_count"] + 1
    ):
        failures.append("Managed scripts/tmp change did not invalidate task")
    if (
        cache_changed["hash"] != managed_changed["hash"]
        or cache_changed["execution_count"] != managed_changed["execution_count"]
    ):
        failures.append("Root generated Moon cache change affected direct inputs")
    if (
        config_changed["hash"] == cache_changed["hash"]
        or config_changed["execution_count"] != cache_changed["execution_count"] + 1
    ):
        failures.append("Workspace config byte change did not invalidate task")
    if (
        nested_cache_changed["hash"] == config_changed["hash"]
        or nested_cache_changed["execution_count"]
        != config_changed["execution_count"] + 1
    ):
        failures.append("Managed nested Moon cache change did not invalidate task")
    receipt_path = ctx.direct_run_dir / "receipt.json"
    receipt = {
        "status": "failed" if failures else "passed",
        "moon_version": subprocess.check_output(
            [*ctx.moon_command, "--version"], text=True
        ).strip(),
        "inputs": DIRECT_INPUTS,
        "production_binding": production_binding,
        "records": [
            baseline,
            nochange,
            ignored,
            generated_ignored,
            source_changed,
            managed_changed,
            cache_changed,
            config_changed,
            nested_cache_changed,
        ],
        "failures": failures,
    }
    receipt_path.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n"
    )
    assert not failures, "; ".join(failures)
    return {"receipt": str(receipt_path), "accepted": True}

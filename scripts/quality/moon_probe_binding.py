from __future__ import annotations

import json
import subprocess
from pathlib import Path
from moon_probe_coverage import (
    validate_root_test_coverage_contract,
)
from moon_probe_inputs import (
    DIRECT_INPUTS,
    ROOT,
    RUNTIME_QUALITY_LEAF_IDS,
    RUNTIME_UNUSED_LEAF_IDS,
    digest,
    moon_json_object,
)
from moon_probe_scheduler import (
    SCHEDULER_DEPENDENCIES,
)


def production_task_input_binding(
    bun: Path, moon_command: list[str], evidence_dir: Path
) -> dict[str, object]:
    config_path = ROOT / "moon.yml"
    source_sha256 = digest(config_path)
    declared_output = subprocess.check_output(
        [
            str(bun),
            "-e",
            (
                "const config = Bun.YAML.parse(await Bun.file(process.argv[1]).text()); "
                "console.log(JSON.stringify(config.tasks));"
            ),
            str(config_path),
        ],
        text=True,
    )
    declared_path = evidence_dir / "production-declared-inputs.json"
    declared_path.write_text(declared_output)
    declared = moon_json_object(json.loads(declared_output))
    assert len(declared) == 56, "Production Moon task count changed"
    validate_root_test_coverage_contract(declared)
    reachability = moon_json_object(declared.get("test-source-reachability"))
    assert reachability.get("command") == ["just", "test-source-reachability"]
    assert reachability.get("deps", []) == []
    source_static = moon_json_object(declared.get("source-static"))
    assert source_static.get("deps") == SCHEDULER_DEPENDENCIES["source-static"]
    runtime_preflight = moon_json_object(declared.get("runtime-asset-script-preflight"))
    classic_evidence = moon_json_object(
        declared.get("runtime-classic-generation-evidence")
    )
    runtime_other = moon_json_object(declared.get("runtime-asset-script-other"))
    runtime_unused = moon_json_object(declared.get("runtime-unused-script-regression"))
    runtime_cas_diagnostic = moon_json_object(
        declared.get("runtime-script-cas-diagnostic")
    )
    runtime_aggregate = moon_json_object(declared.get("runtime-asset-script-test"))
    automation_performance = moon_json_object(
        declared.get("automation-performance-bootstrap-test")
    )
    assert runtime_preflight.get("deps") == ["mathjax-owned-evidence"]
    assert automation_performance.get("deps") == [
        "static",
        "runtime-asset-script-preflight",
    ]
    assert classic_evidence.get("deps") == ["runtime-asset-script-preflight"]
    assert runtime_other.get("deps") == ["runtime-classic-generation-evidence"]
    assert runtime_unused.get("deps") == SCHEDULER_DEPENDENCIES["runtime-unused-script-regression"]
    assert runtime_unused.get("command") == [
        "just",
        "runtime-unused-script-final-verify-run",
    ]
    assert moon_json_object(runtime_unused.get("options")).get("cache") is False
    assert runtime_cas_diagnostic.get("command") == [
        "just",
        "runtime-script-cas-diagnostic-run",
    ]
    assert runtime_cas_diagnostic.get("deps") == [
        "runtime-unused-script-regression"
    ]
    assert moon_json_object(runtime_cas_diagnostic.get("options")).get("cache") is False
    pin_preflight = moon_json_object(declared.get("mathjax-import-pin-preflight"))
    assert pin_preflight.get("command") == ["just", "mathjax-import-pin-preflight"]
    assert pin_preflight.get("deps", []) == []
    lock_pin_check = moon_json_object(declared.get("html-performance-lock-pin-check"))
    assert lock_pin_check.get("command") == [
        "just",
        "html-performance-lock-pin-check",
    ]
    assert lock_pin_check.get("deps", []) == []
    performance_acceptance = moon_json_object(
        declared.get("performance-coverage-acceptance")
    )
    assert performance_acceptance.get("command") == [
        "just",
        "performance-coverage-result-check",
    ]
    assert performance_acceptance.get("deps") == ["performance-coverage"]
    foundation = moon_json_object(declared.get("source-static-foundation"))
    foundation_deps = foundation.get("deps")
    assert isinstance(foundation_deps, list)
    assert "mathjax-import-pin-preflight" in foundation_deps
    assert "html-performance-lock-pin-check" in foundation_deps
    verify_run_count = 0
    legacy_run_count = 0
    for index, leaf in enumerate((*RUNTIME_UNUSED_LEAF_IDS, *RUNTIME_QUALITY_LEAF_IDS)):
        producer = moon_json_object(declared.get(f"{leaf}-producer"))
        previous = (
            "runtime-classic-generation-evidence"
            if index == 0 or index >= len(RUNTIME_UNUSED_LEAF_IDS)
            else f"{RUNTIME_UNUSED_LEAF_IDS[index - 1]}-producer"
        )
        assert producer.get("deps") == [previous]
        command = producer.get("command")
        assert command == ["just", "runtime-unused-script-verify-run", leaf]
        if index < len(RUNTIME_UNUSED_LEAF_IDS):
            verify_run_count += int(command == ["just", "runtime-unused-script-verify-run", leaf])
            legacy_run_count += int(command == ["just", "runtime-unused-script-producer-run", leaf])
        assert producer.get("outputs") == [
            f"tmp/quality/runtime-script-results/{leaf}.json",
            f"tmp/quality/runtime-script-results/{leaf}-current-group-001.xml",
        ]
        assert moon_json_object(producer.get("options")).get("cache") == "local"
        assert producer.get("checks") == [
            {
                "check": "fingerprint",
                "script": f"just runtime-unused-script-cache-key {leaf}",
                "hash": "stdout",
            }
        ]
    assert verify_run_count == len(RUNTIME_UNUSED_LEAF_IDS) == 7
    assert legacy_run_count == 0
    assert runtime_aggregate.get("deps") == SCHEDULER_DEPENDENCIES["runtime-asset-script-test"]
    for name, raw in declared.items():
        task = moon_json_object(raw)
        assert task.get("inputs") == DIRECT_INPUTS, (
            f"Production task {name} does not use exact generated-cache exclusions"
        )
    query_output = subprocess.check_output(
        [
            *moon_command,
            "query",
            "tasks",
            "--project",
            "krr",
            "--cache",
            "read",
            "--color=false",
        ],
        cwd=ROOT,
        text=True,
    )
    query_path = evidence_dir / "production-expanded-tasks.json"
    query_path.write_text(query_output)
    query = moon_json_object(json.loads(query_output))
    projects = moon_json_object(query.get("tasks"))
    tasks = moon_json_object(projects.get("krr"))
    assert set(tasks) == set(declared), (
        "Actual Moon task names differ from current YAML"
    )
    # Moon自身が追加する設定入力を保持し、宣言した入力だけとの混同を防ぐ。
    config_glob = "/.moon/{extensions,toolchains}.{yml,yaml,jsonc,json,pkl,hcl,toml}"
    expected = [*DIRECT_INPUTS, config_glob]
    for name, raw in tasks.items():
        task = moon_json_object(raw)
        inputs = task.get("inputs")
        assert isinstance(inputs, list), f"Actual Moon inputs missing: {name}"
        globs = [moon_json_object(item).get("glob") for item in inputs]
        assert globs == expected, f"Actual Moon input expansion differs: {name} {globs}"
    source_sha256_after = digest(config_path)
    assert source_sha256_after == source_sha256, (
        "Production Moon YAML changed during query"
    )
    return {
        "accepted": True,
        "task_count": len(tasks),
        "task_names": sorted(tasks),
        "declared_inputs": DIRECT_INPUTS,
        "expanded_inputs": expected,
        "source_sha256": source_sha256,
        "source_sha256_before": source_sha256,
        "source_sha256_after": source_sha256_after,
        "declared": str(declared_path),
        "declared_sha256": digest(declared_path),
        "query": str(query_path),
        "query_sha256": digest(query_path),
    }

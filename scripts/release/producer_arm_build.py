from __future__ import annotations
import measurement_command
import measurement_native
import producer_capacity

import json
import subprocess
from pathlib import Path
from typing import cast
from collections.abc import Mapping, Sequence
import verify_html_performance_evidence as gate
import html_performance_frozen_binary as binary_freeze
import html_performance_reference as reference
from producer_limits import REFERENCE_STATE_PATH

from producer_build_environment import _guarded_environment
from producer_build_identity import (
    ArmBuildResult, _bytes, _guard_python_pin, cargo_build_artifacts, expected_build,
)
from producer_environment import _environment_sha256
from producer_input_types import FilePin
from producer_plan_types import CapacityBinding


def guarded_arm_build(root: Path, harness: Path, arm: str, binding: CapacityBinding,
                      source_records: gate.SourceRecords, output: Path, *,
                      historical_source: tuple[Path, reference.ActiveReference] | None = None,
                      git_query: gate.GitQuery | None = None) -> ArmBuildResult:
    import cargo_capacity_guard as capacity
    target, environment, references = _guarded_environment(root, arm, binding)
    capacity.validate_build_selection(harness, environment)
    configs = capacity.cargo_configuration_paths(harness, environment)
    lifecycle_logs = output.parent / f"{output.name}.lifecycle"

    def rustup_query(argv: Sequence[str], cwd: Path, environment: Mapping[str, str]) -> str:
        return measurement_native.command(argv, text=True, cwd=cwd, env=environment, role="tool-query",
                       log_directory=lifecycle_logs)

    def resolve_tool(name: str, cwd: Path) -> gate.RustTool:
        return gate.resolve_rust_tool(root, name, environment, cwd=cwd, query=rustup_query)

    cargo_tool = resolve_tool("cargo", root)
    rustc_tool = resolve_tool("rustc", root)
    gate.require(cargo_tool == resolve_tool("cargo", harness)
                 and rustc_tool == resolve_tool("rustc", harness),
                 "Rust toolchain selection differs between repository and harness")
    cargo, rustc = cargo_tool.executable, rustc_tool.executable
    cargo_launcher_pin = gate.rust_tool_launcher_pin(cargo_tool)
    rustc_launcher_pin = gate.rust_tool_launcher_pin(rustc_tool)
    cargo_info = {"path": str(cargo), "sha256": gate.sha256(cargo)}
    rustc_info = {"path": str(rustc), "sha256": gate.sha256(rustc)}
    capacity.validate_build_executable(root, [str(cargo_tool.launcher), "build"], environment)
    historical_lock: tuple[bytes, str] | None = None
    if historical_source is None:
        source_root, build_records = root, source_records
    else:
        from html_performance_source_materialization import verify_selected_source
        source_root, selection = historical_source
        gate.require(arm == "candidate" and git_query is not None, "historical build source differs")
        build_records = verify_selected_source(root, source_root, selection, git_query=git_query)
        historical_lock = gate.selected_historical_lock(root, selection, git_query=git_query)
    gate.require(harness == source_root / gate.HARNESS_ROOT
                 and gate.sha256(root / gate.HARNESS_ROOT / "Cargo.lock") == gate.LOCK_SHA,
                 "common lock pin differs")
    required = [(root / "scripts/build/cargo_capacity_guard.py", root, source_records),
                (root / "scripts/build/cargo_capacity_guard_lock.py", root, source_records),
                (harness / "Cargo.toml", source_root, build_records),
                (harness / "Cargo.lock", source_root, build_records),
                (harness / "src/main.rs", source_root, build_records),
                (source_root / "Cargo.toml", source_root, build_records),
                (source_root / "crates/katana-render-runtime/Cargo.toml", source_root, build_records)]
    if historical_source is not None:
        required.append((root / gate.HARNESS_ROOT / "Cargo.lock", root, source_records))
    def validate_required(message: str) -> None:
        for path, owner, records in required:
            relative = str(path.relative_to(owner))
            gate.require(not path.is_symlink() and path.resolve() == path and relative in records
                         and records[relative] == (gate.sha256(path), path.stat().st_size), message)
    validate_required("capacity/manifest source binding differs")
    expected_lock_sha = historical_lock[1] if historical_lock is not None else gate.LOCK_SHA
    gate.require(gate.sha256(harness / "Cargo.lock") == expected_lock_sha, "common lock pin differs")
    config_pins = [(path, gate.sha256(path)) for path in configs]
    metadata = measurement_command._measurement_command(
        [str(cargo_tool.launcher), "metadata", "--format-version", "1", "--locked", "--manifest-path",
         str(harness / "Cargo.toml"), "--no-default-features", "--features", arm],
        cwd=harness, env=environment, role="metadata",
        log_directory=lifecycle_logs,
    )
    gate.require(gate._integer(metadata.returncode, "metadata exit") == 0, "metadata failed")
    metadata_stdout = _bytes(metadata.stdout, "metadata stdout")
    metadata_stderr = _bytes(metadata.stderr, "metadata stderr")
    value = gate._object(json.loads(metadata_stdout.decode("utf8"), object_pairs_hook=gate.unique_object), "standalone Cargo metadata")
    gate.require(value.get("workspace_root") == str(harness) and value.get("target_directory") == str(target),
                 "standalone metadata root/target differs")
    retained = capacity.current_build_profiles(target, value, "release")
    capacity.validate_build_selection(harness, environment)
    gate.require(capacity.cargo_configuration_paths(harness, environment) == configs, "Cargo configuration selection changed during metadata")
    gate.require(all(gate.sha256(path) == pin for path, pin in config_pins), "Cargo configuration changed during metadata")
    validate_required("capacity/manifest source changed during metadata")
    expected = expected_build(source_root, harness, arm, value, environment,
                              historical_lock=historical_lock)
    cargo_version = measurement_native.command([str(cargo_tool.launcher), "-vV"], text=True,
        cwd=root, env=environment, role="tool-query", log_directory=lifecycle_logs)
    rustc_version = measurement_native.command([str(rustc_tool.launcher), "-vV"], text=True,
        cwd=root, env=environment, role="tool-query", log_directory=lifecycle_logs)
    producer_capacity.load_capacity_binding(root, binding.document, binding.document_sha256)
    guard_python = _guard_python_pin()
    argv = gate.guarded_build_argv(root, harness, cargo_tool.launcher, arm, binding.state, binding.state_sha256,
                                   references, [str(profile) for profile in retained])
    if binding.state == root / REFERENCE_STATE_PATH:
        # WHY: 先行ビルドで容量が増えても、固定上限まで整理してから次のCargoを起動する。
        admission = argv[:argv.index("--")]
        admission[admission.index("--target-dir")] = "--target"
        measurement_command._measurement_command([*admission, "--require-capacity"], cwd=root, env=environment,
                             role="preflight", log_directory=lifecycle_logs)
        producer_capacity.load_capacity_binding(root, binding.document, binding.document_sha256)
        validate_required("capacity/manifest source changed during build admission")
    output.mkdir(parents=True, exist_ok=False)
    build_lifecycle: list[Path] = []
    result = measurement_command._measurement_command(argv, cwd=root, env=environment, check=False, role="build",
                                  log_directory=lifecycle_logs, lifecycle_sink=build_lifecycle.append)
    gate.require(len(build_lifecycle) == 1 and _guard_python_pin() == guard_python,
                 "guard Python or build lifecycle changed")
    lifecycle_path = build_lifecycle[0]
    lifecycle_pin: FilePin = {"path": str(lifecycle_path), "sha256": gate.sha256(lifecycle_path)}
    raw_stdout = _bytes(result.stdout, "guard stdout")
    raw_stderr = _bytes(result.stderr, "guard stderr")
    stdout_path, stderr_path, metadata_path = output / "cargo.jsonl", output / "guard-cargo.stderr", output / "metadata.json"
    stdout_path.write_bytes(raw_stdout)
    stderr_path.write_bytes(raw_stderr)
    metadata_path.write_bytes(metadata_stdout)
    metadata_stderr_path = output / "metadata.stderr"
    metadata_stderr_path.write_bytes(metadata_stderr)
    pins: list[FilePin] = [{"path": str(p), "sha256": gate.sha256(p)}
                           for p in (stdout_path, stderr_path, metadata_path, metadata_stderr_path)]
    build_exit = gate._integer(result.returncode, "build exit")
    if build_exit != 0:
        raise subprocess.CalledProcessError(build_exit, argv, output=raw_stdout, stderr=raw_stderr)
    binary, artifacts = cargo_build_artifacts(raw_stdout, expected, target)
    producer_capacity.load_capacity_binding(root, binding.document, binding.document_sha256)
    capacity.validate_build_selection(harness, environment)
    gate.require(capacity.cargo_configuration_paths(harness, environment) == configs, "Cargo configuration selection changed during build")
    gate.require(all(gate.sha256(path) == pin for path, pin in config_pins), "Cargo configuration changed during build")
    validate_required("capacity/manifest source changed during build")
    if historical_source is not None:
        from html_performance_source_materialization import verify_selected_source
        gate.require(verify_selected_source(root, source_root, historical_source[1], git_query=git_query) == build_records,
                     "historical build source changed")
    cargo_version_after = measurement_native.command([str(cargo_tool.launcher), "-vV"], text=True,
        cwd=root, env=environment, role="tool-query", log_directory=lifecycle_logs)
    rustc_version_after = measurement_native.command([str(rustc_tool.launcher), "-vV"], text=True,
        cwd=root, env=environment, role="tool-query", log_directory=lifecycle_logs)
    cargo_tool_after = resolve_tool("cargo", root)
    rustc_tool_after = resolve_tool("rustc", root)
    cargo_harness_after = resolve_tool("cargo", harness)
    rustc_harness_after = resolve_tool("rustc", harness)
    gate.require(cargo_tool_after == cargo_tool and rustc_tool_after == rustc_tool
                 and cargo_harness_after == cargo_tool_after and rustc_harness_after == rustc_tool_after
                 and cargo_version_after == cargo_version and rustc_version_after == rustc_version
                 and gate.sha256(cargo_tool.dispatcher) == cargo_launcher_pin["sha256"]
                 and gate.sha256(rustc_tool.dispatcher) == rustc_launcher_pin["sha256"]
                 and gate.sha256(cargo) == cargo_info["sha256"] and gate.sha256(rustc) == rustc_info["sha256"],
                 "Cargo/Rustc executable changed during build")
    frozen = output / "binary" / "krr-html-performance-harness"
    checksum = binary_freeze.freeze_binary(binary, frozen)
    proof: gate.JsonObject = {"schema": "krr-html-performance-build-artifact-v3", "arm": arm,
        "argv": argv, "buildExit": build_exit, "expectedHarness": expected.harness,
        "guardPython": guard_python, "guardLifecycleRef": lifecycle_pin,
        "expectedRuntime": expected.runtime, "artifacts": artifacts, "rawPins": pins,
        "lockSha256": expected_lock_sha, "selectedBinary": {"path": str(binary), "sha256": checksum},
        "frozenBinary": {"path": str(frozen), "sha256": checksum},
        "cargoLauncher": cargo_launcher_pin, "cargoExecutable": cargo_info,
        "cargoConfigPins": [{"path": str(path), "sha256": pin} for path, pin in config_pins],
        "rustcLauncher": rustc_launcher_pin, "rustcExecutable": rustc_info,
        "buildEnvironmentSha256": _environment_sha256(environment),
        "toolVersions": {"cargo": cargo_version, "rustc": rustc_version}}
    config_file_pins: list[FilePin] = [{"path": str(path), "sha256": pin} for path, pin in config_pins]
    python_ref = cast(FilePin, guard_python["executable"])
    tool_pins: list[FilePin] = [
        {"path": str(cargo_tool.dispatcher), "sha256": gate._text(cargo_launcher_pin["sha256"], "Cargo dispatcher SHA")},
        {"path": str(rustc_tool.dispatcher), "sha256": gate._text(rustc_launcher_pin["sha256"], "Rustc dispatcher SHA")},
        {"path": str(cargo), "sha256": cargo_info["sha256"]},
        {"path": str(rustc), "sha256": rustc_info["sha256"]},
    ]
    return ArmBuildResult(configs, frozen, checksum, proof,
                          [*pins, *config_file_pins, lifecycle_pin, python_ref, *tool_pins])

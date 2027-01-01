from __future__ import annotations

import subprocess
import time
from pathlib import Path
from native_cli_build_bindings import Bindings
import cargo_capacity_guard_native_cli_observation as guard
from cargo_capacity_guard_lock import retained_profile_paths
from cargo_capacity_guard import JsonObject, _array, _object, _text
from cargo_capacity_guard_state import REFERENCE_STATE_PATH
import produce_html_performance_evidence as owner


def _capacity_preflight(bindings: Bindings, root: Path, attempt: Path) -> JsonObject:
    """native観測内の整理を避けるため、request発行前に既存guardで容量を確保する。"""
    tools = _object(bindings.tools, "bound tools")
    python = _text(_object(tools["python3"], "python3 tool")["path"], "python3 path")
    argv = [python, str(root / "scripts/build/cargo_capacity_guard.py"),
            "--root", str(root), "--target", str(root / "target"),
            "--state", str(root / REFERENCE_STATE_PATH),
            "--require-capacity", "--print-json"]
    debug_profile = root / "target" / "debug"
    if debug_profile.exists() or debug_profile.is_symlink():
        retained = retained_profile_paths(root / "target", [debug_profile])
        guard.require(len(retained) == 1, "debug profile retention is ambiguous")
        argv.extend(["--retain-profile", str(retained[0])])
    def observe(log_directory: Path) -> tuple[subprocess.CompletedProcess[bytes], Path, JsonObject,
                                                JsonObject, int, int]:
        lifecycle_paths: list[Path] = []
        started_ns = time.time_ns()
        result = owner._measurement_command(
            argv, role="preflight", log_directory=log_directory,
            cwd=root, env=dict(bindings.child_environment), check=False,
            lifecycle_sink=lifecycle_paths.append, native_attempt_token=attempt.name,
        )
        ended_ns = time.time_ns()
        guard.require(len(lifecycle_paths) == 1, "capacity preflight lifecycle must be unique")
        lifecycle_path = lifecycle_paths[0]
        lifecycle = guard.parse_json(lifecycle_path.read_bytes())
        report = guard.parse_json(result.stdout)
        return result, lifecycle_path, lifecycle, report, started_ns, ended_ns

    def evidence_record(result: subprocess.CompletedProcess[bytes], lifecycle_path: Path,
                        lifecycle: JsonObject, report: JsonObject,
                        started_ns: int, ended_ns: int) -> JsonObject:
        raw = _array(lifecycle["raw"], "capacity preflight raw")
        guard.require(len(raw) == 2, "capacity preflight raw streams are incomplete")
        stdout = guard.file_record(Path(_text(_object(raw[0], "capacity stdout")["path"], "stdout path")))
        stderr = guard.file_record(Path(_text(_object(raw[1], "capacity stderr")["path"], "stderr path")))
        return {"argv": argv, "cwd": str(root), "actualExit": result.returncode, "reaped": True,
                "stdout": stdout, "stderr": stderr, "lifecycle": guard.file_record(lifecycle_path),
                "startedNs": str(started_ns), "endedNs": str(ended_ns), "report": report}

    def require_closed_lifecycle(result: subprocess.CompletedProcess[bytes], lifecycle: JsonObject) -> None:
        guard.require(lifecycle.get("exitCode") == result.returncode
                      and lifecycle.get("groupClosed") is True
                      and lifecycle.get("rawFdsClosed") is True,
                      "capacity preflight lifecycle is incomplete")

    first, first_lifecycle_path, first_lifecycle, first_report, first_started_ns, first_ended_ns = observe(
        attempt / "capacity-preflight")
    first_record = evidence_record(first, first_lifecycle_path, first_lifecycle, first_report,
                                   first_started_ns, first_ended_ns)
    cleanup_status = first_report.get("cleanup_status")
    first_shows_cleanup = (bool(first_report.get("removed")) or bool(first_report.get("cleanup_attempts"))
                           or cleanup_status != "not-needed")
    cleanup_observation: JsonObject | None = None
    refresh_observation: JsonObject | None = None
    if first_shows_cleanup:
        cleanup_path = attempt / "capacity-preflight-cleanup-observation.json"
        guard.exclusive_json(cleanup_path,
                             {"schema": "krr-native-cli-capacity-preflight-cleanup-v1",
                              **first_record})
        cleanup_observation = guard.file_record(cleanup_path)
    guard.require(first.returncode == 0, "capacity preflight did not admit the fixed capacity")
    require_closed_lifecycle(first, first_lifecycle)
    cleanup_ran = (bool(first_report.get("removed")) or bool(first_report.get("cleanup_attempts"))
                   or cleanup_status == "completed" or cleanup_status == "incomplete")
    if cleanup_ran:
        guard.require(cleanup_status == "completed" or cleanup_status == "incomplete",
                      "capacity preflight cleanup status is not recoverable")
    else:
        guard.require(cleanup_status == "not-needed",
                      "capacity preflight cleanup status is not recoverable")
    if cleanup_ran:
        guard.require(first.returncode == 0, "capacity preflight did not admit the fixed capacity")
        result, lifecycle_path, lifecycle, report, started_ns, ended_ns = observe(
            attempt / "capacity-preflight-refresh")
        fresh_record = evidence_record(result, lifecycle_path, lifecycle, report, started_ns, ended_ns)
        refresh_path = attempt / "capacity-preflight-refresh-observation.json"
        guard.exclusive_json(refresh_path,
                             {"schema": "krr-native-cli-capacity-preflight-refresh-v1",
                              **fresh_record})
        refresh_observation = guard.file_record(refresh_path)
        guard.require(result.returncode == 0,
                      "capacity preflight did not admit the fixed capacity")
        require_closed_lifecycle(result, lifecycle)
        guard.require(not report.get("removed") and not report.get("cleanup_attempts"),
                      "fresh capacity preflight attempted cleanup")
        guard.require(report.get("cleanup_status") == "not-needed",
                      "fresh capacity preflight cleanup status is unknown")
    else:
        result, lifecycle_path, lifecycle, report = first, first_lifecycle_path, first_lifecycle, first_report
        started_ns, ended_ns = first_started_ns, first_ended_ns
        guard.require(result.returncode == 0 and lifecycle.get("exitCode") == 0,
                      "capacity preflight did not admit the fixed capacity")
    guard.validate_capacity_report(report, root / "target")
    evidence = {"schema": "krr-native-cli-capacity-preflight-v1",
                **evidence_record(result, lifecycle_path, lifecycle, report, started_ns, ended_ns),
                "cleanupObservation": cleanup_observation,
                "refreshObservation": refresh_observation}
    guard.exclusive_json(attempt / "capacity-preflight.json", evidence)
    return evidence


def _prebuild_rust_facts_host(bindings: Bindings) -> owner.NativeCliCommandEvidence:
    environment = bindings.child_environment
    guard.require(guard.REQUEST_ENV not in environment and guard.REQUEST_SHA_ENV not in environment,
                  "Rust facts host prebuild must precede the CLI request")
    rtk = _text(bindings.tools["rtk"]["path"], "RTK path")
    just = _text(bindings.tool_launchers["just"]["path"], "Just launcher path")
    return bindings.run([rtk, "proxy", just, "rust-facts-host-prebuild"],
                        "build", "rust-facts-host-prebuild")

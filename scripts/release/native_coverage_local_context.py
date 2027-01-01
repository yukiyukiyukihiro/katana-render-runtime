#!/usr/bin/env python3
"""Collect a privacy-safe local macOS host context for native coverage reuse."""
from __future__ import annotations
import coverage_host_files

import os
import platform
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native_coverage_dependency_tree import (
    LocalCoverageContextError as LocalCoverageContextError,
    _file_identity as _file_identity,
)
from coverage_dependency_tree import (
    _cargo_metadata_commands as _cargo_metadata_commands,
    _dependency_tree_digest as _dependency_tree_digest,
)
from coverage_host_binaries import (
    _macho_rpaths as _macho_rpaths, _record_macho_closure as _record_macho_closure,
)
from coverage_host_files import (
    CONTEXT_STAGE_WORKERS as CONTEXT_STAGE_WORKERS, MISS_REASON_CODES as MISS_REASON_CODES,
    SCHEMA as SCHEMA, TOOLS as TOOLS, UNSUPPORTED_ENV as UNSUPPORTED_ENV,
    VOLATILE_ENV as VOLATILE_ENV, _canonical as _canonical,
    _record_environment as _record_environment, _run as _run,
)
from coverage_host_fonts import _record_font_rows as _record_font_rows
from coverage_host_metadata import _record_cargo_metadata as _record_cargo_metadata
from coverage_host_binaries import _record_command, _record_plantuml, _rust_tool_paths
from coverage_host_files import _path_id, _record_file, _sha256
from coverage_host_fonts import _record_fonts
from coverage_host_metadata import _record_cargo_dependencies


def _collect_tool_stage(repo: Path, env: Mapping[str, str]) -> tuple[dict[str, str], dict[str, dict[str, object]], float]:
    started = time.perf_counter()
    records: dict[str, dict[str, object]] = {}
    tools: dict[str, str] = {}
    tools["rustc"] = _record_command("rustc", ["rustc", "--version"], records, "rustc")
    tools["cargo"] = _record_command("cargo", ["cargo", "--version"], records, "cargo")
    tools["cargoLlvmCov"] = _record_command("cargo-llvm-cov", ["cargo", "llvm-cov", "--version"], records, "cargoLlvmCov")
    tools["cargoNextest"] = _record_command("cargo-nextest", ["cargo", "nextest", "--version"], records, "cargoNextest")
    tools["llvm"] = ""
    tools["java"] = _record_command("java", ["java", "-version"], records, "java")
    tools["bun"] = _record_command("bun", ["bun", "--version"], records, "bun")
    tools["node"] = _record_command("node", ["node", "--version"], records, "node")
    tools["python"] = _record_command("python3", ["python3", "--version"], records, "python")
    tools["graphviz"] = _record_command("dot", ["dot", "-V"], records, "graphviz")
    tools["plantuml"] = _record_plantuml(repo, records, env)
    tools["llvm"] = _rust_tool_paths(records)
    system_profiler = Path("/usr/sbin/system_profiler")
    _record_file(system_profiler, records, "tool:system-profiler")
    _record_macho_closure(system_profiler, records, "system-profiler")
    java_home = Path(coverage_host_files._run(["/usr/libexec/java_home"])).resolve(strict=True)
    java_home_tool = Path("/usr/libexec/java_home")
    _record_file(java_home_tool, records, "tool:java-home")
    for relative in ("release", "lib/modules", "lib/server/libjvm.dylib"):
        runtime_file = java_home / relative
        _record_file(runtime_file, records, f"java-runtime:{relative}")
        if relative.endswith(".dylib"):
            _record_macho_closure(runtime_file, records, "java-runtime")
    for base in (repo, *repo.parents):
        for relative in (".cargo/config", ".cargo/config.toml", "rust-toolchain", "rust-toolchain.toml"):
            candidate = base / relative
            if candidate.exists() or candidate.is_symlink():
                _record_file(candidate, records, f"repo-config:{_path_id(candidate)}")
    for config_path in (Path.home() / ".cargo" / "config", Path.home() / ".cargo" / "config.toml",
                        Path.home() / ".rustup" / "settings.toml"):
        if config_path.exists() or config_path.is_symlink():
            _record_file(config_path, records, f"user-config:{_path_id(config_path)}")
    return tools, records, time.perf_counter() - started


def _collect_cargo_stage(repo: Path) -> tuple[dict[str, dict[str, object]], dict[str, object], float]:
    started = time.perf_counter()
    records: dict[str, dict[str, object]] = {}
    profile: dict[str, object] = {}
    _record_cargo_dependencies(repo, records, profile)
    return records, profile, time.perf_counter() - started


def _collect_font_stage() -> tuple[dict[str, dict[str, object]], float]:
    started = time.perf_counter()
    records: dict[str, dict[str, object]] = {}
    _record_fonts(records)
    return records, time.perf_counter() - started


def collect_font_inventory() -> tuple[str, int]:
    """Return the validated macOS font inventory digest and record count."""
    records: dict[str, dict[str, object]] = {}
    _record_fonts(records)
    return _sha256(_canonical(records)), len(records)


def _merge_stage_records(stage_records: tuple[dict[str, dict[str, object]], ...]) -> dict[str, dict[str, object]]:
    records: dict[str, dict[str, object]] = {}
    for stage in stage_records:
        overlap = records.keys() & stage.keys()
        if overlap:
            raise LocalCoverageContextError("identity_record_collision")
        records.update(stage)
    return records


def _collect_stages(repo: Path, env: Mapping[str, str]) -> tuple[
    dict[str, str], dict[str, dict[str, object]], dict[str, object], dict[str, float]
]:
    with ThreadPoolExecutor(max_workers=coverage_host_files.CONTEXT_STAGE_WORKERS) as executor:
        tool_future = executor.submit(_collect_tool_stage, repo, env)
        cargo_future = executor.submit(_collect_cargo_stage, repo)
        font_future = executor.submit(_collect_font_stage)
        tools, tool_records, tool_seconds = tool_future.result()
        cargo_records, cargo_profile, cargo_seconds = cargo_future.result()
        font_records, font_seconds = font_future.result()
    records = _merge_stage_records((tool_records, cargo_records, font_records))
    timings = {
        "toolAndRuntimeIdentitySeconds": tool_seconds,
        "cargoMetadataAndDependencySeconds": cargo_seconds,
        "fontInventorySeconds": font_seconds,
    }
    return tools, records, cargo_profile, timings


def _collect(repo: Path, env: Mapping[str, str], profile: dict[str, object] | None = None) -> dict[str, object]:
    started = time.perf_counter()
    if platform.system() != "Darwin" or platform.machine() not in {"arm64", "aarch64"}:
        raise LocalCoverageContextError("unsupported_host_profile")
    tools, records, cargo_profile, stage_timings = _collect_stages(repo, env)
    environment_sha = coverage_host_files._record_environment(env)
    host = {
        "os": "macOS", "productVersion": coverage_host_files._run(["sw_vers", "-productVersion"]),
        "buildVersion": coverage_host_files._run(["sw_vers", "-buildVersion"]), "architecture": platform.machine(),
    }
    resources_sha = _sha256(_canonical(records))
    if profile is not None:
        profile.update(cargo_profile)
        profile.update({
            "schema": "krr-native-local-coverage-profile-v1",
            "cacheable": True,
            "environmentSha256": environment_sha,
            "resourcesSha256": resources_sha,
            "recordCount": len(records),
            **stage_timings,
            "totalSeconds": time.perf_counter() - started,
        })
    return {
        "schema": SCHEMA, "cacheable": True, "missReasons": [], "host": host, "tools": tools,
        "environmentSha256": environment_sha,
        "resourcesSha256": resources_sha,
    }


def collect_local_context(repo: Path, env: Mapping[str, str] | None = None) -> dict[str, object]:
    """Return a stable local context; unsupported/incomplete hosts are non-cacheable."""
    active_env = os.environ if env is None else env
    profile_path = active_env.get("KRR_LOCAL_COVERAGE_PROFILE_PATH", "")
    profile: dict[str, object] | None = {} if profile_path else None
    try:
        context = _collect(repo.resolve(strict=True), active_env, profile)
    except (LocalCoverageContextError, OSError, ValueError, RuntimeError, UnicodeError, KeyError, TypeError, IndexError) as error:
        reason = str(error) if isinstance(error, LocalCoverageContextError) else "host_context_unavailable"
        if reason not in MISS_REASON_CODES:
            reason = "host_context_unavailable"
        context = {
            "schema": SCHEMA, "cacheable": False, "missReasons": [reason],
            "host": {"os": platform.system(), "productVersion": "unknown", "buildVersion": "unknown",
                     "architecture": platform.machine()},
            "tools": {key: "unknown" for key in TOOLS},
            "environmentSha256": _sha256(b"unavailable"), "resourcesSha256": _sha256(b"unavailable"),
        }
    if profile is not None:
        profile.setdefault("schema", "krr-native-local-coverage-profile-v1")
        profile["cacheable"] = context["cacheable"]
        profile["missReasons"] = context["missReasons"]
        try:
            profile_fd = os.open(profile_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                 getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(profile_fd, "wb") as output:
                output.write(_canonical(profile) + b"\n")
        except OSError as error:
            raise LocalCoverageContextError("host_context_unavailable") from error
    context["hostContextSha256"] = _sha256(_canonical(context))
    return context

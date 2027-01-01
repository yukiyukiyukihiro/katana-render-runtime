from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from collections.abc import Mapping
from pathlib import Path
from native_coverage_dependency_tree import (
    LocalCoverageContextError as LocalCoverageContextError,
    _file_identity as _file_identity,
)


SCHEMA = "krr-native-local-coverage-context-v1"


CONTEXT_STAGE_WORKERS = 3


TOOLS = ("rustc", "cargo", "cargoLlvmCov", "cargoNextest", "llvm", "java", "bun", "node", "python", "graphviz", "plantuml")


VOLATILE_ENV = frozenset({
    "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_ACTION", "GITHUB_ACTIONS",
    "_", "PWD", "OLDPWD", "SHLVL",
    "MOON_CACHE_DIR", "MOON_PROJECT_ID", "MOON_PROJECT_ROOT", "MOON_PROJECT_SOURCE",
    "MOON_PROJECT_SNAPSHOT", "MOON_TARGET", "MOON_TASK_ID", "MOON_TASK_HASH",
    # 再試行カウンタは入力ではなく実行時だけ付くため、キー計算時との一致を保つ。
    # https://moonrepo.dev/docs/env-vars#during-retries
    "MOON_TASK_RETRY_ATTEMPT", "MOON_TASK_RETRY_TOTAL",
    "MOON_WORKSPACE_ROOT", "MOON_WORKING_DIR", "KRR_LOCAL_COVERAGE_PROFILE_PATH",
    "CODEX_TOOL_CALL_ID",
    # 検証ランチャーの出力先所有を管理する実行ごとの識別子であり、検査入力ではない。
    "WORKSPACE_RUST_CLEANUP_SCOPE",
})


UNSUPPORTED_ENV = frozenset({
    "CARGO_BUILD_RUSTFLAGS", "CARGO_BUILD_TARGET", "CARGO_ENCODED_RUSTFLAGS", "CARGO_HOME",
    "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTUP_TOOLCHAIN", "RUSTDOCFLAGS",
    "LLVM_COV", "LLVM_PROFDATA", "LLVM_PROFILE_FILE", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS",
    "_JAVA_OPTIONS", "DYLD_INSERT_LIBRARIES", "DYLD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT",
    "FONTCONFIG_FILE", "FONTCONFIG_PATH", "FONTCONFIG_SYSROOT", "KRR_PLANTUML_CACHE_DIR",
})


MISS_REASON_CODES = frozenset({
    "required_identity_command_unavailable", "required_identity_command_failed", "identity_file_not_regular",
    "identity_file_unavailable", "tool_version_unavailable", "tool_version_not_path_free",
    "llvm_version_unavailable", "required_tool_unavailable", "required_tool_not_regular",
    "unsupported_tool_override", "macho_dependency_list_unavailable", "macho_dependency_unresolved",
    "rust_target_unavailable", "plantuml_cache_override", "plantuml_pin_unavailable",
    "plantuml_checksum_mismatch", "rust_standard_library_unavailable", "font_inventory_invalid", "font_inventory_empty",
    "font_inventory_incomplete", "font_file_unavailable", "font_face_inventory_incomplete",
    "unsupported_host_profile", "cargo_dependency_metadata_unavailable",
    "cargo_dependency_graph_invalid", "cargo_dependency_source_unavailable",
    "cargo_dependency_source_changed", "cargo_dependency_source_symlink",
    "cargo_dependency_source_unsupported_file", "identity_record_collision",
})


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def _run(argv: list[str], *, timeout: int = 45) -> str:
    try:
        result = subprocess.run(argv, text=True, capture_output=True, check=False, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LocalCoverageContextError("required_identity_command_unavailable") from error
    if result.returncode:
        raise LocalCoverageContextError("required_identity_command_failed")
    return result.stdout.strip() if result.stdout.strip() else result.stderr.strip()


def _record_file(path: Path, records: dict[str, dict[str, object]], role: str) -> bytes:
    try:
        metadata = path.stat()
        if not stat.S_ISREG(metadata.st_mode):
            raise LocalCoverageContextError("identity_file_not_regular")
        data = path.read_bytes()
    except OSError as error:
        raise LocalCoverageContextError("identity_file_unavailable") from error
    records[role] = {"sha256": _sha256(data), "size": len(data)}
    return data


def _path_id(path: Path) -> str:
    return _sha256(os.fsencode(str(path.resolve(strict=True))))


def _tool_version(argv: list[str], label: str) -> str:
    output = _run(argv)
    first = next((" ".join(line.split()) for line in output.splitlines() if line.strip()), "")
    if not first or len(first) > 120 or any(ord(char) < 32 for char in first):
        raise LocalCoverageContextError("tool_version_unavailable")
    summary = " ".join(first.split())
    if "/" in summary or "\\" in summary:
        raise LocalCoverageContextError("tool_version_not_path_free")
    return summary


def _llvm_version(path: Path) -> str:
    output = _run([str(path), "--version"])
    match = re.search(r"\bLLVM version ([0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9._-]+)?)", output)
    if match is None:
        raise LocalCoverageContextError("llvm_version_unavailable")
    return f"LLVM {match.group(1)}"


def _resolve_tool(name: str) -> Path:
    found = shutil.which(name)
    if found is None:
        raise LocalCoverageContextError("required_tool_unavailable")
    try:
        path = Path(found).resolve(strict=True)
        if not stat.S_ISREG(path.stat().st_mode):
            raise LocalCoverageContextError("required_tool_not_regular")
    except OSError as error:
        raise LocalCoverageContextError("required_tool_unavailable") from error
    return path


def _record_environment(env: Mapping[str, str]) -> str:
    unexpected = [name for name, value in env.items() if value and name in UNSUPPORTED_ENV]
    if unexpected:
        raise LocalCoverageContextError("unsupported_tool_override")
    rustflags = env.get("RUSTFLAGS", "")
    if rustflags and rustflags != "-D warnings":
        raise LocalCoverageContextError("unsupported_tool_override")
    values: dict[str, str] = {}
    for name, value in env.items():
        if name in VOLATILE_ENV:
            continue
        # 同じ検索先の再登場はコマンドの選択順を変えず、Bun/Moonの入れ子で増える。
        values[name] = os.pathsep.join(dict.fromkeys(value.split(os.pathsep))) if name == "PATH" else value
    return _sha256(_canonical(values))

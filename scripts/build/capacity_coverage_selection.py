from __future__ import annotations
import capacity_build_profile
import capacity_coverage_storage
import capacity_incremental

import re
from pathlib import Path
from collections.abc import Mapping

from capacity_cleanup_policy import _cargo_configuration
from capacity_nextest import _coverage_config_path, _unwrap_cargo, _validate_nextest_thread_tail
from capacity_policy import (
    CANONICAL_UUID_RE, COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX, DIAGNOSTIC_PROFILE_RE,
    RETRY_PROFILE_RE,
)
from capacity_values import _object


def _validate_test_only_coverage_scope(root: Path) -> None:
    source_root = root / "scripts/html/performance-harness/src"
    try:
        source_root_real = source_root.resolve(strict=True)
        matches = [
            path for path in source_root.rglob("*.rs")
            if re.search(COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX,
                         path.relative_to(root).as_posix()) is not None
        ]
    except (OSError, ValueError) as error:
        raise RuntimeError("test-only coverage source scope is unavailable") from error
    if not matches:
        raise RuntimeError("test-only coverage exclusion matched no source files")
    for path in matches:
        try:
            resolved = path.resolve(strict=True)
            if (path.is_symlink() or not resolved.is_relative_to(source_root_real)
                    or not path.is_file()):
                raise RuntimeError("test-only coverage source escaped its fixed scope")
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError) as error:
            raise RuntimeError("test-only coverage source cannot be authenticated") from error
        first_line = source.splitlines()[0] if source else ""
        if first_line != "#![cfg(test)]":
            raise RuntimeError("test-only coverage source must start with its cfg(test) inner attribute")


def _validate_coverage_environment(root: Path, target: Path, selected: Path,
                                   environment: Mapping[str, str], manifest: Path,
                                   *, profile_pool_name: str | None = None) -> None:
    if (target != root / "target" or environment.get("CARGO_TARGET_DIR") != str(target)
            or environment.get("CARGO_LLVM_COV_TARGET_DIR") != str(selected)):
        raise RuntimeError("coverage target environment differs from its fixed domain")
    if any(name in environment for name in ("CARGO_LLVM_COV_BUILD_DIR", "CARGO_BUILD_BUILD_DIR")):
        raise RuntimeError("coverage directory/profile overrides are unsupported")
    profile_name = environment.get("LLVM_PROFILE_FILE_NAME")
    if profile_pool_name is not None:
        if profile_pool_name == "diagnostic":
            valid = isinstance(profile_name, str) and DIAGNOSTIC_PROFILE_RE.fullmatch(profile_name) is not None
        elif profile_pool_name == "retry":
            valid = isinstance(profile_name, str) and RETRY_PROFILE_RE.fullmatch(profile_name) is not None
        else:
            valid = profile_name == profile_pool_name
        if not valid:
            raise RuntimeError("coverage requires the fixed process/profile LLVM pool name")
    elif profile_name is not None:
        raise RuntimeError("coverage directory/profile overrides are unsupported")
    capacity_coverage_storage._coverage_stamp(manifest, regular=True)
    for config_path in capacity_incremental.cargo_configuration_paths(root, environment):
        capacity_coverage_storage._coverage_stamp(config_path, regular=True)
    capacity_build_profile.validate_build_selection(root, environment)
    for config_path in capacity_incremental.cargo_configuration_paths(root, environment):
        config = _cargo_configuration(config_path)
        build = _object(config.get("build", {}), "Cargo build configuration")
        configured_env = _object(config.get("env", {}), "Cargo environment configuration")
        if "build-dir" in build or any(name in configured_env for name in (
                "CARGO_TARGET_DIR", "CARGO_LLVM_COV_TARGET_DIR", "CARGO_LLVM_COV_BUILD_DIR",
                "CARGO_BUILD_BUILD_DIR", "LLVM_PROFILE_FILE_NAME")):
            raise RuntimeError("configured coverage directory/profile overrides are unsupported")


def _coverage_nextest_collection_selection(root: Path, target: Path, command: list[str],
                                           environment: Mapping[str, str]) -> tuple[str, Path]:
    selected = target / "llvm-cov-target"
    output = root / "tmp/quality/standalone-performance-coverage/root.json"
    config = root / "scripts/release/nextest-local-user.toml"
    words = _unwrap_cargo(command)
    if "--no-report" in words:
        return _coverage_nextest_retry_selection(root, target, words, environment)
    if len(words) not in (18, 19) or Path(words[0]).name != "cargo" or words[1:3] != ["llvm-cov", "nextest"]:
        raise RuntimeError("root nextest collection requires the fixed Cargo llvm-cov caller")
    expected = ["cargo", "llvm-cov", "nextest", "--workspace", "--all-targets", "--all-features",
                "--locked", "--cargo-profile", "krr-coverage", "--no-fail-fast", "--retries", "0",
                "--user-config-file", str(config), "--json", "--summary-only", "--output-path", str(output)]
    if words[:18] != expected:
        raise RuntimeError("root nextest collection command differs from its fixed report contract")
    _validate_nextest_thread_tail(words[18:], "root nextest collection test threads must be a positive trailing value")
    _coverage_config_path(root, str(config))
    _validate_coverage_environment(root, target, selected, environment, root / "Cargo.toml",
                                   profile_pool_name="krr-nextest-%4m.profraw")
    return "test", selected


def _coverage_nextest_retry_selection(root: Path, target: Path, words: list[str],
                                      environment: Mapping[str, str]) -> tuple[str, Path]:
    selected = target / "llvm-cov-target"
    config = root / "scripts/release/nextest-local-user.toml"
    expected = ["cargo", "llvm-cov", "nextest", "--workspace", "--all-targets", "--all-features",
                "--locked", "--cargo-profile", "krr-coverage", "--no-report",
                "--no-fail-fast", "--retries", "0", "--user-config-file", str(config)]
    if words[:15] != expected:
        raise RuntimeError("root nextest retry command differs from its fixed no-report contract")
    tail = words[15:]
    if tail and tail[0].startswith("--test-threads="):
        _validate_nextest_thread_tail(tail[:1], "root nextest retry test threads must be a positive trailing value")
        tail = tail[1:]
    if tail and (len(tail) != 2 or tail[0] != "-R" or CANONICAL_UUID_RE.fullmatch(tail[1]) is None):
        raise RuntimeError("root nextest retry requires an optional complete canonical run UUID")
    _coverage_config_path(root, str(config))
    _validate_coverage_environment(root, target, selected, environment, root / "Cargo.toml",
                                   profile_pool_name="retry")
    return "test", selected

from __future__ import annotations
import cargo_capacity_guard_build_script_ownership

import json
import os
import subprocess
import shutil
from pathlib import Path
from collections.abc import Mapping
from cargo_capacity_guard_build_script_ownership import SourcePin
from cargo_capacity_guard_selected_cache_ownership import (
    _tool_pin,
)

from capacity_nextest import _unwrap_cargo
from capacity_policy import CLIPPY_DENY_FLAGS, JsonObject
from capacity_values import _object


def _check_domain_command(root: Path, domain: str, command: list[str]) -> str:
    words = _unwrap_cargo(command)
    if not words or Path(words[0]).name != "cargo" or len(words) < 2 or words[1] != "clippy":
        raise RuntimeError("check domain only admits the fixed Cargo clippy commands")
    cargo_token = words[0]
    words = words[2:]
    expected_tail = ["--", *CLIPPY_DENY_FLAGS]
    if len(words) < len(expected_tail) or words[-len(expected_tail):] != expected_tail:
        raise RuntimeError("check domain Clippy deny flags differ from the fixed strict recipe")
    options = words[:-len(expected_tail)]
    if len(options) < 2 or options[:1] != ["-j"] or not options[1].isdecimal() or int(options[1]) < 1:
        raise RuntimeError("check domain requires a positive fixed Clippy job count")
    options = options[2:]
    if domain == "root":
        expected = ["--workspace", "--all-targets", "--all-features"]
        if options != expected:
            raise RuntimeError("root check domain requires the fixed workspace Clippy recipe")
    else:
        feature = domain.removeprefix("performance-")
        expected = ["--manifest-path", "scripts/html/performance-harness/Cargo.toml",
                    "--all-targets", "--no-default-features", "--features", feature, "--locked"]
        if options != expected:
            raise RuntimeError("performance check domain requires its fixed standalone feature recipe")
    return cargo_token


def _command_evidence(root: Path, cargo: str, domain: str,
                      environment: Mapping[str, str]) -> tuple[JsonObject, str]:
    manifest = root / ("Cargo.toml" if domain == "root" else "scripts/html/performance-harness/Cargo.toml")
    command = [cargo, "metadata", "--no-deps", "--locked", "--format-version", "1",
               "--manifest-path", str(manifest)]
    if domain == "root":
        command.append("--all-features")
    else:
        command += ["--no-default-features", "--features", domain.removeprefix("performance-")]
    try:
        result = subprocess.run(command, cwd=root, env=dict(environment), text=True,
                                capture_output=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("check domain Cargo metadata or toolchain is unavailable") from error
    if result.returncode != 0:
        raise RuntimeError("check domain Cargo metadata query failed")
    try:
        metadata = _object(json.loads(result.stdout), "check domain Cargo metadata")
    except json.JSONDecodeError as error:
        raise RuntimeError("check domain Cargo metadata is invalid JSON") from error
    return metadata, result.stdout


def _check_domain_tool_pins(root: Path, cargo: str, environment: Mapping[str, str]) -> tuple[
        tuple[Path, SourcePin, str], tuple[Path, SourcePin, str],
        tuple[SourcePin, str], tuple[SourcePin, str], SourcePin]:
    path = os.pathsep.join(str(Path(part) if Path(part).is_absolute() else root / part)
                           for part in os.get_exec_path(environment))
    cargo_path = shutil.which(cargo, path=path)
    rustup = shutil.which("rustup", path=path)
    if cargo_path is None or rustup is None:
        raise RuntimeError("check domain physical Cargo/rustup tools cannot be proven")
    cargo_tool = _tool_pin(cargo_path, ("-Vv",), "cargo", root)
    rustup_pin = cargo_capacity_guard_build_script_ownership.source_pin(Path(rustup).resolve(strict=True))
    try:
        selection = subprocess.run([rustup, "which", "rustc"], cwd=root, env=dict(environment),
                                   text=True, capture_output=True, timeout=15, check=False)
        clippy_selection = subprocess.run([rustup, "which", "clippy-driver"], cwd=root,
                                          env=dict(environment), text=True, capture_output=True,
                                          timeout=15, check=False)
        cargo_clippy_selection = subprocess.run([rustup, "which", "cargo-clippy"], cwd=root,
                                                env=dict(environment), text=True, capture_output=True,
                                                timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("check domain effective Rust toolchain is unavailable") from error
    if selection.returncode or clippy_selection.returncode or cargo_clippy_selection.returncode:
        raise RuntimeError("check domain effective Rust toolchain is unavailable")
    rustc_path = Path(selection.stdout.strip())
    clippy_path = Path(clippy_selection.stdout.strip())
    cargo_clippy_path = Path(cargo_clippy_selection.stdout.strip())
    if (not rustc_path.is_absolute() or rustc_path.resolve() != rustc_path
            or not clippy_path.is_absolute() or clippy_path.resolve() != clippy_path
            or not cargo_clippy_path.is_absolute() or cargo_clippy_path.resolve() != cargo_clippy_path):
        raise RuntimeError("check domain effective Rust tool paths are not canonical")
    rustc_tool = _tool_pin(str(rustc_path), ("-vV",), "rustc", root)
    try:
        clippy_version = subprocess.run([str(clippy_path), "--version"], cwd=root,
                                        env=dict(environment), text=True, capture_output=True,
                                        timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("check domain effective Clippy driver is unavailable") from error
    if clippy_version.returncode or not clippy_version.stdout.strip().startswith("clippy "):
        raise RuntimeError("check domain effective Clippy driver identity is unsupported")
    driver_pin = cargo_capacity_guard_build_script_ownership.source_pin(clippy_path)
    try:
        cargo_clippy_version = subprocess.run([str(cargo_clippy_path), "--version"], cwd=root,
                                              env=dict(environment), text=True, capture_output=True,
                                              timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("check domain Cargo Clippy subcommand is unavailable") from error
    if (cargo_clippy_version.returncode or cargo_clippy_version.stdout.strip()
            != clippy_version.stdout.strip()):
        raise RuntimeError("check domain Cargo Clippy subcommand and driver do not match")
    cargo_clippy_pin = cargo_capacity_guard_build_script_ownership.source_pin(cargo_clippy_path)
    return (cargo_tool, rustc_tool, (cargo_clippy_pin, cargo_clippy_version.stdout.strip()),
            (driver_pin, clippy_version.stdout.strip()), rustup_pin)


def _verify_check_domain_tool_pins(
    pins: tuple[tuple[Path, SourcePin, str], tuple[Path, SourcePin, str],
                tuple[SourcePin, str], tuple[SourcePin, str], SourcePin],
) -> None:
    cargo, rustc, cargo_clippy, clippy, rustup = pins
    if (cargo[0].resolve(strict=True) != cargo[1].path
            or cargo_capacity_guard_build_script_ownership.source_pin(cargo[1].path) != cargo[1]
            or rustc[0].resolve(strict=True) != rustc[1].path
            or cargo_capacity_guard_build_script_ownership.source_pin(rustc[1].path) != rustc[1]
            or cargo_capacity_guard_build_script_ownership.source_pin(cargo_clippy[0].path) != cargo_clippy[0]
            or cargo_capacity_guard_build_script_ownership.source_pin(clippy[0].path) != clippy[0]
            or cargo_capacity_guard_build_script_ownership.source_pin(rustup.path) != rustup):
        raise RuntimeError("check domain physical toolchain changed during cleanup")

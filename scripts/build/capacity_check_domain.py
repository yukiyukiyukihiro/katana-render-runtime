from __future__ import annotations
import capacity_build_profile
import capacity_cleanup_policy
import capacity_coverage_storage
import capacity_incremental
import capacity_input_identity

import hashlib
import os
import shutil
from pathlib import Path
from collections.abc import Callable, Mapping
from cargo_capacity_guard_lock import (retained_profile_paths)

from capacity_check_command import (
    _check_domain_command, _check_domain_tool_pins, _command_evidence,
    _verify_check_domain_tool_pins,
)
from capacity_cleanup_policy import _cargo_configuration
from capacity_policy import CHECK_DOMAINS, JsonObject
from capacity_values import _array, _object, _text


def check_domain_retained_profiles(root: Path, domain: str, values: list[str]) -> tuple[Path, ...]:
    if not values:
        return ()
    target = root / "target"
    profile = target / "llvm-cov-target/krr-coverage"
    if domain not in CHECK_DOMAINS or values != [str(profile)]:
        raise RuntimeError("check domain only permits the canonical root coverage profile")
    return retained_profile_paths(target, values)


def check_domain_selection(root: Path, target: Path, domain: str, command: list[str],
                           environment: Mapping[str, str]) -> tuple[JsonObject, Callable[[], None]]:
    if domain not in CHECK_DOMAINS or target != root / "target":
        raise RuntimeError("check domain requires the canonical aggregate target")
    if (environment.get("CARGO_TARGET_DIR") != str(target)
            or any(name in environment for name in (
                "CARGO_BUILD_TARGET", "CARGO_BUILD_BUILD_DIR", "CARGO_LLVM_COV_TARGET_DIR",
                "CARGO_LLVM_COV_BUILD_DIR", "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "RUSTC_BOOTSTRAP", "RUSTUP_TOOLCHAIN", "CARGO_ENCODED_RUSTFLAGS",
                "LLVM_PROFILE_FILE_NAME"))
            or any(name.startswith(("CARGO_TARGET_", "CARGO_PROFILE_"))
                   and name != "CARGO_TARGET_DIR" for name in environment)
            or environment.get("RUSTFLAGS") != "-D warnings"):
        raise RuntimeError("check domain target, compiler, or profile environment is unsupported")
    cargo_token = _check_domain_command(root, domain, command)
    capacity_build_profile.validate_build_selection(root, environment)
    capacity_build_profile.validate_build_executable(root, command, environment)
    if not capacity_cleanup_policy.selected_namespace_supported(root):
        raise RuntimeError("check domain compiler or Cargo configuration cannot be proven")
    selected_manifest = root / "scripts/html/performance-harness/Cargo.toml"
    workspace_manifests = [root / "Cargo.toml"]
    if domain != "root":
        workspace_manifests.append(selected_manifest)
    for workspace_manifest in workspace_manifests:
        workspace_config = _cargo_configuration(workspace_manifest).get("workspace", {})
        if not isinstance(workspace_config, dict):
            raise RuntimeError("check domain workspace selection is unsupported")
        workspace_members = workspace_config.get("members", [])
        if (not isinstance(workspace_members, list)
                or any(not isinstance(member, str) or any(token in member for token in ("*", "?", "["))
                       for member in workspace_members)):
            raise RuntimeError("check domain workspace globs are unsupported")
    for config_path in capacity_incremental.cargo_configuration_paths(root, environment):
        configuration = _cargo_configuration(config_path)
        configured_env = _object(configuration.get("env", {}), "Cargo environment configuration")
        if any(name in configured_env for name in (
                "CARGO_TARGET_DIR", "CARGO_BUILD_TARGET", "CARGO_BUILD_BUILD_DIR", "RUSTFLAGS",
                "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTUP_TOOLCHAIN")):
            raise RuntimeError("check domain configured environment override is unsupported")
    manifest = selected_manifest
    root_manifest = root / "Cargo.toml"
    pinned_files = [root_manifest, root / "Cargo.lock", manifest, manifest.with_name("Cargo.lock"),
                    root / "rust-toolchain", root / "rust-toolchain.toml",
                    manifest.parent / "rust-toolchain", manifest.parent / "rust-toolchain.toml"]
    rustup_home = Path(environment.get("RUSTUP_HOME", str(Path.home() / ".rustup")))
    if rustup_home.is_absolute():
        pinned_files.append(rustup_home / "settings.toml")

    def file_snapshot() -> dict[Path, tuple[int, int, int, int, int, int, str]]:
        values: dict[Path, tuple[int, int, int, int, int, int, str]] = {}
        try:
            for path in dict.fromkeys((*pinned_files, *capacity_incremental.cargo_configuration_paths(root, environment))):
                if not path.exists():
                    continue
                stamp = capacity_coverage_storage._coverage_stamp(path, regular=True)
                values[path] = (*stamp, hashlib.sha256(path.read_bytes()).hexdigest())
        except OSError as error:
            raise RuntimeError("check domain source, lockfile, or Cargo configuration is unavailable") from error
        return values

    before_files = file_snapshot()
    cargo = shutil.which(cargo_token, path=os.pathsep.join(
        str(Path(part) if Path(part).is_absolute() else root / part)
        for part in os.get_exec_path(environment)))
    if cargo is None:
        raise RuntimeError("check domain Cargo executable is unavailable")
    tools = _check_domain_tool_pins(root, cargo, environment)
    root_metadata, root_json = _command_evidence(root, cargo, "root", environment)
    selected_metadata, selected_json = _command_evidence(root, cargo, domain, environment)
    _verify_check_domain_tool_pins(tools)
    expected_workspace = root if domain == "root" else manifest.parent
    for metadata in (root_metadata, selected_metadata):
        workspace_root = Path(_text(metadata.get("workspace_root"), "Cargo workspace root"))
        if not workspace_root.is_absolute() or workspace_root.resolve() != workspace_root:
            raise RuntimeError("check domain Cargo workspace root is not canonical")
    if Path(_text(root_metadata.get("workspace_root"), "root workspace root")) != root:
        raise RuntimeError("root Cargo metadata belongs to another workspace")
    if Path(_text(selected_metadata.get("workspace_root"), "selected workspace root")) != expected_workspace:
        raise RuntimeError("selected Cargo metadata belongs to another workspace")
    selected_members = set(_text(value, "selected workspace member") for value in
                           _array(selected_metadata.get("workspace_members"), "selected workspace members"))
    selected_packages = [_object(value, "selected package") for value in
                         _array(selected_metadata.get("packages"), "selected packages")]
    selected_manifests = [Path(_text(package.get("manifest_path"), "selected package manifest"))
                          for package in selected_packages if package.get("id") in selected_members]
    if domain == "root" and any(
            not value.is_absolute() or value.resolve() != value or not value.is_relative_to(root)
            for value in selected_manifests):
        raise RuntimeError("root Cargo workspace contains a noncanonical or external manifest")
    if (domain != "root" and (len(selected_members) != 1 or len(selected_manifests) != 1
                               or selected_manifests[0] != manifest)):
        raise RuntimeError("selected Cargo metadata is not owned by the harness manifest")
    for metadata in (root_metadata, selected_metadata):
        if (metadata.get("target_directory") != str(target)
                or Path(_text(metadata.get("build_directory"), "Cargo build directory")).resolve()
                != Path(_text(root_metadata.get("build_directory"), "root Cargo build directory")).resolve()):
            raise RuntimeError("check domain metadata target or build directory differs from root Cargo")
    if Path(_text(root_metadata.get("build_directory"), "Cargo build directory")).resolve() != target:
        raise RuntimeError("check domain requires the canonical root Cargo build directory")
    if file_snapshot() != before_files:
        raise RuntimeError("check domain source, lockfile, or Cargo configuration changed during metadata")

    input_check = capacity_input_identity._selected_input_check(root, root_metadata, include_target_inputs=True)
    same_input_scope = domain == "root" and root_json == selected_json
    selected_input_check = (
        input_check if same_input_scope
        else capacity_input_identity._selected_input_check(root, selected_metadata, include_target_inputs=True)
    )

    def verify() -> None:
        if dict(environment) != dict(os.environ):
            raise RuntimeError("check domain environment changed during cleanup")
        if file_snapshot() != before_files:
            raise RuntimeError("check domain source, lockfile, or Cargo configuration changed during cleanup")
        input_check()
        if selected_input_check is not input_check:
            selected_input_check()
        _verify_check_domain_tool_pins(tools)
        if not root_json or not selected_json:
            raise RuntimeError("check domain Cargo metadata evidence is incomplete")

    return root_metadata, verify

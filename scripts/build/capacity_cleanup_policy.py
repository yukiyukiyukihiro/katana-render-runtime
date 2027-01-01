from __future__ import annotations
import capacity_incremental
import capacity_input_identity
import cargo_capacity_guard_build_script_ownership
import cargo_capacity_guard_selected_cache_ownership

import json
import os
import subprocess
import sys
from pathlib import Path
from collections.abc import Callable
from types import FunctionType, ModuleType
from dataclasses import replace
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
)

from capacity_incremental import selected_package_incremental_prefixes
from capacity_policy import JsonObject
from capacity_values import _array, _object, _text


def selected_namespace_supported(root: Path) -> bool:
    # crate 名を変える設定の下では、Cargo target 名による namespace 証明を使わない。
    if (any(os.environ.get(key) for key in ("RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP", "CARGO_ENCODED_RUSTFLAGS"))
            or any(value for key, value in os.environ.items()
                   if key.startswith("CARGO_BUILD_RUST") or key.startswith("CARGO_TARGET_") and key.endswith("_RUSTFLAGS"))
            or os.environ.get("RUSTFLAGS", "") not in ("", "-D warnings")):
        return False
    for path in capacity_incremental.cargo_configuration_paths(root, os.environ):
        configuration = _cargo_configuration(path)
        build = _object(configuration.get("build", {}), "Cargo build configuration")
        if (any(key in build for key in ("rustc", "rustc-wrapper", "rustc-workspace-wrapper", "rustflags"))
                or "target" in configuration):
            return False
    return True


def selected_package_cleanup(
    root: Path, target: Path, command: list[str], metadata: JsonObject,
    capture_ownership: Callable[[BuildScriptOwnership], None] | None = None,
    capture_selected_cache: Callable[[SelectedCacheOwnership], None] | None = None,
) -> tuple[list[str], Callable[[], None] | None]:
    cargo = list(command)
    if cargo and Path(cargo[0]).name == "rtk":
        cargo.pop(0)
        if cargo and cargo[0] == "proxy":
            cargo.pop(0)
    if (not cargo or Path(cargo[0]).name != "cargo" or cargo[1:] not in (
        ["build", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"],
        ["build", "--offline", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"],
    )):
        return [], None
    verify = capacity_input_identity._selected_input_check(root, metadata)
    verify()
    if not selected_namespace_supported(root):
        return [], None
    verify()
    result = subprocess.run(
        [cargo[0], "metadata", "--offline", "--locked", "--all-features", "--format-version", "1",
         "--manifest-path", str(root / "Cargo.toml")],
        cwd=root, env=os.environ.copy(), text=True, capture_output=True, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("selected dependency metadata is unavailable; artifacts retained")
    full = _object(json.loads(result.stdout), "selected dependency metadata")
    if (full.get("target_directory") != str(target) or full.get("build_directory") != metadata.get("build_directory")
            or full.get("workspace_members") != metadata.get("workspace_members")
            or sorted((_text(_object(item, "package")["id"], "package id"),
                       _text(_object(item, "package")["manifest_path"], "manifest path"))
                      for item in _array(full["packages"], "packages")
                      if _object(item, "package")["id"] in _array(full["workspace_members"], "workspace members"))
            != sorted((_text(_object(item, "package")["id"], "package id"),
                       _text(_object(item, "package")["manifest_path"], "manifest path"))
                      for item in _array(metadata["packages"], "packages"))):
        raise RuntimeError("selected dependency metadata differs from retained build inputs")
    prefixes = selected_package_incremental_prefixes(root, full)
    verify()
    if capture_ownership is not None:
        proof = cargo_capacity_guard_build_script_ownership.build_script_ownership(root, target, full, verify)
        if capture_selected_cache is not None:
            original_orphan = proof
            selected_cache = cargo_capacity_guard_selected_cache_ownership.create_selected_cache_ownership(root, target, full, verify, cargo[0])
            original_cache_check = selected_cache.verify

            def verify_combined() -> None:
                original_orphan.verify()
                original_cache_check()

            proof = replace(original_orphan, verify=verify_combined)
            capture_selected_cache(replace(selected_cache, verify=verify_combined))
        capture_ownership(proof)
        return prefixes, proof.verify
    return prefixes, verify


def _cargo_configuration(path: Path) -> JsonObject:
    parser_root = Path(__file__).resolve().parents[1] / "release"
    cached = sys.modules.get("toml_loader")
    if cached is not None:
        if type(cached) is not ModuleType or "__getattr__" in vars(cached):
            raise ImportError("Cargo configuration parser cache has an unsupported module")
        factory = vars(cached).get("load_toml_parser")
        if not isinstance(factory, FunctionType) or Path(factory.__code__.co_filename).resolve() != parser_root / "toml_loader.py":
            raise ImportError("Cargo configuration parser cache has a foreign origin")
    # build CLI からも検証済みの共有 parser を使い、探索範囲を残さない。
    sys.path.insert(0, str(parser_root))
    try:
        from toml_loader import load_toml_parser
    finally:
        sys.path.remove(str(parser_root))
    if not isinstance(load_toml_parser, FunctionType) or Path(load_toml_parser.__code__.co_filename).resolve() != parser_root / "toml_loader.py":
        raise ImportError("Cargo configuration parser has a foreign origin")
    return _object(load_toml_parser().loads(path.read_text(encoding="utf-8")), "Cargo configuration")

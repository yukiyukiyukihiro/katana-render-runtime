from __future__ import annotations

import re
from pathlib import Path
from collections.abc import Mapping

from capacity_policy import JsonObject
from capacity_values import _array, _object, _text


def _incremental_names(package: JsonObject, scope: str, inventory: bool = False) -> list[str]:
    names = []
    targets = _array(package.get("targets"), f"{scope} targets")
    if inventory and not targets:
        raise RuntimeError(f"{scope} targets are incomplete")
    for item in targets:
        target = _object(item, f"{scope} target")
        kinds = [_text(kind, f"{scope} target kind")
                 for kind in _array(target.get("kind"), f"{scope} target kinds")]
        if inventory and (not kinds or not set(kinds).issubset({
            "bin", "lib", "rlib", "dylib", "cdylib", "staticlib", "proc-macro",
            "example", "test", "bench", "custom-build",
        })):
            raise RuntimeError(f"{scope} target kinds are incomplete or unknown")
        if "custom-build" in kinds and not inventory:
            continue
        name = target.get("name")
        pattern = r"[A-Za-z0-9_][A-Za-z0-9_-]*" if inventory else r"[A-Za-z_][A-Za-z0-9_-]*"
        if not isinstance(name, str) or not re.fullmatch(pattern, name):
            raise RuntimeError(f"{scope} target crate name is invalid")
        names.append(name.replace("-", "_") + "-")
        if inventory and "custom-build" in kinds:
            # Cargo の汎用 build script 名は metadata target 名にかかわらず保護する。
            names.append("build_script_build-")
    return names


def runtime_incremental_prefixes(root: Path, metadata: object) -> list[str]:
    value = _object(metadata, "cargo metadata")
    manifest = str(root / "crates/katana-render-runtime/Cargo.toml")
    packages = [_object(package, "cargo package")
                for package in _array(value.get("packages", []), "cargo packages")]
    packages = [package for package in packages
                if package.get("manifest_path") == manifest]
    if not packages:
        return []
    if len(packages) != 1:
        raise RuntimeError("runtime package metadata is not unique")
    return sorted(set(_incremental_names(packages[0], "runtime")))


def cargo_configuration_paths(root: Path, environment: Mapping[str, str]) -> list[Path]:
    home = Path(environment.get("CARGO_HOME", str(Path.home() / ".cargo")))
    if not home.is_absolute():
        raise RuntimeError("retained build profile requires absolute CARGO_HOME")
    bases = [directory / ".cargo" for directory in (root, *root.parents)] + [home]
    paths = []
    for base in dict.fromkeys(bases):
        for name in ("config", "config.toml"):
            path = base / name
            try:
                path.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise RuntimeError("Cargo configuration selection is unavailable") from exc
            paths.append(path)
            break
    return paths


def selected_package_incremental_prefixes(root: Path, metadata: object) -> list[str]:
    value = _object(metadata, "selected package metadata")
    members = {_text(item, "workspace member")
               for item in _array(value["workspace_members"], "workspace members")}
    packages: dict[str, JsonObject] = {}
    namespaces: dict[str, set[str]] = {}
    custom_names = {"build_script_build-"}
    for item in _array(value["packages"], "selected packages"):
        package = _object(item, "selected package")
        identity = _text(package["id"], "package id")
        if identity in packages:
            raise RuntimeError("duplicate selected package metadata")
        packages[identity] = package
        for name in _incremental_names(package, "selected package", inventory=True):
            namespaces.setdefault(name, set()).add(identity)
        for target in _array(package["targets"], "inventory targets"):
            if "custom-build" in _array(_object(target, "inventory target")["kind"], "inventory target kinds"):
                custom_names.update(_incremental_names({"targets": [target]}, "custom-build", inventory=True))
    if not members.issubset(packages):
        raise RuntimeError("workspace package metadata is incomplete")
    selected = [identity for identity in members
                if packages[identity].get("manifest_path") == str(root / "crates/kdr-linter/Cargo.toml")
                and packages[identity].get("name") == "kdr-linter"]
    if len(selected) != 1 or sum(
        _object(item, "selected target").get("name") == "mathjax_consumer_facts"
        and _object(item, "selected target").get("kind") == ["bin"]
        for item in _array(packages[selected[0]]["targets"], "selected targets")
    ) != 1:
        raise RuntimeError("canonical selected host package is missing")
    resolve = _object(value["resolve"], "selected resolve")
    edges: dict[str, list[str]] = {}
    for item in _array(resolve["nodes"], "resolve nodes"):
        node = _object(item, "resolve node")
        identity = _text(node["id"], "resolve id")
        if identity in edges or identity not in packages:
            raise RuntimeError("duplicate or unknown resolve node")
        edges[identity] = [_text(_object(dep, "resolve dependency")["pkg"], "dependency package")
                           for dep in _array(node["deps"], "resolve dependencies")]
    if set(edges) != set(packages) or any(dep not in edges for deps in edges.values() for dep in deps):
        raise RuntimeError("selected dependency graph is incomplete")
    closure: set[str] = set()
    pending = selected.copy()
    while pending:
        identity = pending.pop()
        if identity not in closure:
            closure.add(identity)
            pending.extend(edges[identity])
    eligible: set[str] = set()
    for identity in members - closure:
        manifest = Path(_text(packages[identity]["manifest_path"], "workspace manifest"))
        if not manifest.is_absolute() or manifest.resolve() != manifest or not manifest.is_relative_to(root):
            raise RuntimeError("workspace manifest is not canonical and contained")
        eligible.update(name for name in _incremental_names(packages[identity], "unselected workspace")
                        if name not in custom_names and namespaces[name] == {identity})
    return sorted(eligible)

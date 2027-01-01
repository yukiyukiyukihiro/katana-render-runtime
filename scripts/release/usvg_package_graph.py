from __future__ import annotations

import shlex
import sys
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]


_loader_root = str(ROOT / "scripts" / "release")


sys.path.insert(0, _loader_root)


try:
    from toml_loader import load_toml_parser as load_toml_parser
finally:
    sys.path.remove(_loader_root)


_expected_loader = (ROOT / "scripts" / "release" / "toml_loader.py").resolve()


if any(Path(origin).resolve() != _expected_loader for origin in (sys.modules["toml_loader"].__file__ or "", load_toml_parser.__code__.co_filename)):
    raise ImportError("loaded TOML helper is outside the owned release directory")


tomllib = load_toml_parser()


MANIFEST = ROOT / "crates/katana-render-runtime/Cargo.toml"


RUNTIME_PACKAGE = "katana-render-runtime"


USVG_PACKAGE = "usvg"


RESVG_PACKAGE_NAMES = frozenset(("resvg", "katana-resvg"))


USVG_PACKAGE_NAMES = frozenset(("usvg", "katana-usvg"))


SKRIFA_PACKAGE = "skrifa"


CommandRunner = Callable[..., "subprocess.CompletedProcess[bytes] | subprocess.CompletedProcess[str]"]


def parse_cargo_command(value: str) -> list[str]:
    """Parse the configured cargo command without invoking a shell."""

    if "\0" in value:
        raise ValueError("--cargo must not contain a NUL byte")
    try:
        command = shlex.split(value, posix=True)
    except ValueError as error:
        raise ValueError(f"invalid --cargo command: {error}") from error
    if not command:
        raise ValueError("--cargo must not be empty")
    return command


def _mapping(value: Any, description: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"cargo metadata {description} must be an object")
    return value


def _metadata_indexes(
    metadata: Mapping[str, Any],
) -> tuple[dict[str, Mapping[str, Any]], dict[str, Mapping[str, Any]]]:
    packages_value = metadata.get("packages")
    resolve_value = _mapping(metadata.get("resolve"), "resolve")
    nodes_value = resolve_value.get("nodes")
    if not isinstance(packages_value, list) or not isinstance(nodes_value, list):
        raise ValueError("cargo metadata is missing packages or resolve nodes")

    packages: dict[str, Mapping[str, Any]] = {}
    for item in packages_value:
        package = _mapping(item, "package")
        package_id = package.get("id")
        if not isinstance(package_id, str) or package_id in packages:
            raise ValueError("cargo metadata contains an invalid or duplicate package id")
        packages[package_id] = package

    nodes: dict[str, Mapping[str, Any]] = {}
    for item in nodes_value:
        node = _mapping(item, "resolve node")
        package_id = node.get("id")
        if not isinstance(package_id, str) or package_id in nodes:
            raise ValueError("cargo metadata contains an invalid or duplicate resolve node id")
        nodes[package_id] = node
    return packages, nodes


def _resolve_edges(node: Mapping[str, Any], package_name: str) -> set[str]:
    dependencies = node.get("deps")
    if not isinstance(dependencies, list):
        raise ValueError("cargo metadata resolve node is missing dependency edges")
    targets: set[str] = set()
    for edge_value in dependencies:
        edge = _mapping(edge_value, "resolve dependency edge")
        if edge.get("name") != package_name:
            continue
        kinds = edge.get("dep_kinds")
        if not isinstance(kinds, list):
            raise ValueError("cargo metadata dependency edge is missing dependency kinds")
        if any(_mapping(kind, "dependency kind").get("kind") is None for kind in kinds):
            package_id = edge.get("pkg")
            if not isinstance(package_id, str):
                raise ValueError("cargo metadata dependency edge has an invalid package id")
            targets.add(package_id)
    return targets


def _single_dependency_id(
    nodes: Mapping[str, Mapping[str, Any]],
    node_id: str,
    dependency_name: str,
) -> str:
    node = nodes.get(node_id)
    if node is None:
        raise ValueError(f"cargo metadata is missing dependency node {node_id}")
    targets = _resolve_edges(node, dependency_name)
    if len(targets) != 1:
        raise ValueError(f"expected one resolved {dependency_name} package, found {len(targets)}")
    return next(iter(targets))


def _validate_renderer_package(
    packages: Mapping[str, Mapping[str, Any]],
    package_id: str,
    package_names: frozenset[str],
    label: str,
) -> Mapping[str, Any]:
    package = packages.get(package_id)
    if package is None:
        raise ValueError(f"cargo metadata is missing resolved {label} package {package_id}")
    if package.get("name") not in package_names:
        raise ValueError(f"resolved {label} package has an unexpected name")
    source = package.get("source")
    if not isinstance(source, str) or not source.startswith("registry+"):
        raise ValueError(f"resolved {label} package is not from a registry")
    return package


def _validate_reachable_graph(
    packages: Mapping[str, Mapping[str, Any]],
    nodes: Mapping[str, Mapping[str, Any]],
    root_id: str,
) -> None:
    reachable: set[str] = set()
    pending = [root_id]
    while pending:
        package_id = pending.pop()
        if package_id in reachable:
            continue
        if package_id not in packages or package_id not in nodes:
            raise ValueError(f"cargo metadata resolution is missing package node {package_id}")
        reachable.add(package_id)
        dependencies = nodes[package_id].get("deps")
        if not isinstance(dependencies, list):
            raise ValueError("cargo metadata resolve node is missing dependency edges")
        for edge_value in dependencies:
            edge = _mapping(edge_value, "resolve dependency edge")
            target = edge.get("pkg")
            if not isinstance(target, str):
                raise ValueError("cargo metadata dependency edge has an invalid package id")
            pending.append(target)

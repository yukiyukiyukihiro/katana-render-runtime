from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from usvg_package_graph import (
    RESVG_PACKAGE_NAMES, RUNTIME_PACKAGE, SKRIFA_PACKAGE, USVG_PACKAGE, USVG_PACKAGE_NAMES,
    _mapping, _metadata_indexes, _single_dependency_id, _validate_reachable_graph,
    _validate_renderer_package, tomllib,
)


def select_usvg_package(
    metadata: Mapping[str, Any],
) -> tuple[Mapping[str, Any], Mapping[str, Any], Mapping[str, Any], Mapping[str, Mapping[str, Any]]]:
    """Select the single usvg package reachable from KRR's resolved graph."""

    packages, nodes = _metadata_indexes(metadata)
    members = metadata.get("workspace_members")
    if not isinstance(members, list):
        raise ValueError("cargo metadata is missing workspace members")
    runtime_ids = [
        package_id
        for package_id in members
        if isinstance(package_id, str)
        and package_id in packages
        and packages[package_id].get("name") == RUNTIME_PACKAGE
    ]
    if len(runtime_ids) != 1:
        raise ValueError(f"expected one workspace {RUNTIME_PACKAGE} package, found {len(runtime_ids)}")

    runtime_id = runtime_ids[0]
    runtime = packages[runtime_id]
    runtime_node = nodes[runtime_id]
    _validate_reachable_graph(packages, nodes, runtime_id)
    resvg_id = _single_dependency_id(nodes, runtime_id, "resvg")
    _validate_renderer_package(packages, resvg_id, RESVG_PACKAGE_NAMES, "resvg")
    usvg_id = _single_dependency_id(nodes, resvg_id, USVG_PACKAGE)
    usvg = _validate_renderer_package(packages, usvg_id, USVG_PACKAGE_NAMES, USVG_PACKAGE)
    return runtime, runtime_node, usvg, nodes


def skrifa_requirement(usvg: Mapping[str, Any]) -> str:
    """Read usvg's single normal registry requirement for skrifa."""

    source = usvg.get("source")
    dependencies = usvg.get("dependencies")
    if not isinstance(source, str) or not isinstance(dependencies, list):
        raise ValueError("selected usvg package is missing registry source or dependencies")
    candidates = []
    for item in dependencies:
        dependency = _mapping(item, "package dependency")
        if dependency.get("name") != SKRIFA_PACKAGE or dependency.get("kind") is not None:
            continue
        if dependency.get("source") != source:
            raise ValueError("usvg's skrifa dependency uses a different registry")
        requirement = dependency.get("req")
        if not isinstance(requirement, str) or not requirement.strip():
            raise ValueError("usvg's skrifa dependency has an invalid requirement")
        candidates.append(requirement)
    if len(candidates) != 1:
        raise ValueError(f"expected one normal registry {SKRIFA_PACKAGE} dependency in usvg, found {len(candidates)}")
    return candidates[0]


def runtime_skrifa_requirement(runtime: Mapping[str, Any], registry: str) -> str:
    dependencies = runtime.get("dependencies")
    if not isinstance(dependencies, list):
        raise ValueError("KRR runtime package is missing dependency metadata")
    candidates = []
    for item in dependencies:
        dependency = _mapping(item, "package dependency")
        if dependency.get("name") != SKRIFA_PACKAGE or dependency.get("kind") is not None:
            continue
        if dependency.get("source") != registry:
            raise ValueError("KRR's skrifa dependency uses a different registry")
        requirement = dependency.get("req")
        if not isinstance(requirement, str) or not requirement.strip():
            raise ValueError("KRR's skrifa dependency has an invalid requirement")
        candidates.append(requirement)
    if len(candidates) != 1:
        raise ValueError(f"expected one direct normal registry {SKRIFA_PACKAGE} dependency in KRR, found {len(candidates)}")
    return candidates[0]


def _caret_equivalent(left: str, right: str) -> bool:
    """Treat only Cargo's omitted-caret spelling as equivalent."""

    return (left[1:] if left.startswith("^") else left) == (right[1:] if right.startswith("^") else right)


def sync_manifest_text(contents: str, requirement: str) -> tuple[str, bool]:
    """Update only the direct string dependency in the package's [dependencies]."""

    if not requirement or requirement != requirement.strip() or '"' in requirement or "\n" in requirement:
        raise ValueError("usvg's skrifa requirement cannot be written as a TOML string")
    try:
        manifest = tomllib.loads(contents)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"cannot parse KRR Cargo.toml: {error}") from error
    if not isinstance(manifest, dict) or not all(isinstance(key, str) for key in manifest):
        raise ValueError("KRR Cargo.toml must be a table with string keys")
    dependencies = manifest.get("dependencies")
    if not isinstance(dependencies, dict) or not isinstance(dependencies.get(SKRIFA_PACKAGE), str):
        raise ValueError("KRR direct skrifa dependency must be a string requirement")
    current = dependencies[SKRIFA_PACKAGE]
    if _caret_equivalent(current, requirement):
        return contents, False

    lines = contents.splitlines(keepends=True)
    section: str | None = None
    matches: list[tuple[int, re.Match[str]]] = []
    assignment = re.compile(r'^(\s*skrifa\s*=\s*)"([^"\r\n]*)"(\s*(?:#.*)?)(\r?\n)?$')
    for index, line in enumerate(lines):
        header = re.match(r"^\s*\[([^\]]+)\]\s*(?:#.*)?(?:\r?\n)?$", line)
        if header is not None:
            section = header.group(1)
        elif section == "dependencies":
            match = assignment.match(line)
            if match is not None:
                matches.append((index, match))
    if len(matches) != 1:
        raise ValueError(f"expected one string skrifa assignment in [dependencies], found {len(matches)}")
    index, match = matches[0]
    lines[index] = f'{match.group(1)}"{requirement}"{match.group(3)}{match.group(4) or ""}'
    return "".join(lines), True

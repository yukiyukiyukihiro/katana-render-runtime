from __future__ import annotations
import coverage_dependency_tree
import coverage_host_files

import json
import stat
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import cast
from native_coverage_dependency_tree import (
    LocalCoverageContextError as LocalCoverageContextError,
    _file_identity as _file_identity,
)
from coverage_dependency_tree import _cargo_metadata_commands
from coverage_host_files import _canonical, _path_id, _sha256


def _record_cargo_metadata(repo: Path, label: str, metadata: object,
                           records: dict[str, dict[str, object]],
                           dependency_digests: dict[Path, tuple[str, int, int]]) -> None:
    if not isinstance(metadata, dict):
        raise LocalCoverageContextError("cargo_dependency_graph_invalid")
    packages = metadata.get("packages")
    resolve = metadata.get("resolve")
    nodes = resolve.get("nodes") if isinstance(resolve, dict) else None
    if not isinstance(packages, list) or not isinstance(nodes, list):
        raise LocalCoverageContextError("cargo_dependency_graph_invalid")
    selected: dict[str, dict[str, object]] = {}
    node_ids: set[str] = set()
    for node in nodes:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str):
            raise LocalCoverageContextError("cargo_dependency_graph_invalid")
        node_id = cast(str, node["id"])
        if node_id in node_ids:
            raise LocalCoverageContextError("cargo_dependency_graph_invalid")
        node_ids.add(node_id)
        selected[node_id] = node
    package_by_id: dict[str, dict[str, object]] = {}
    for package in packages:
        if not isinstance(package, dict) or not isinstance(package.get("id"), str):
            raise LocalCoverageContextError("cargo_dependency_graph_invalid")
        package_id = cast(str, package["id"])
        if package_id in package_by_id:
            raise LocalCoverageContextError("cargo_dependency_graph_invalid")
        package_by_id[package_id] = package
    if node_ids - package_by_id.keys():
        raise LocalCoverageContextError("cargo_dependency_graph_invalid")
    resolution_rows = []
    external: dict[Path, list[dict[str, str]]] = {}
    repo_root = repo.resolve(strict=True)
    for package_id in sorted(node_ids):
        node = selected[package_id]
        features = node.get("features")
        dependencies = node.get("deps")
        if (not isinstance(features, list) or any(not isinstance(item, str) for item in features)
                or not isinstance(dependencies, list)):
            raise LocalCoverageContextError("cargo_dependency_graph_invalid")
        deps_rows = []
        for dependency in dependencies:
            if not isinstance(dependency, dict) or not isinstance(dependency.get("pkg"), str):
                raise LocalCoverageContextError("cargo_dependency_graph_invalid")
            dependency_name = dependency.get("name")
            dep_kinds = dependency.get("dep_kinds")
            if (not isinstance(dependency_name, str) or not isinstance(dep_kinds, list)
                    or any(not isinstance(item, dict) for item in dep_kinds)):
                raise LocalCoverageContextError("cargo_dependency_graph_invalid")
            deps_rows.append({
                "name": dependency_name, "package": dependency["pkg"],
                "kinds": dep_kinds,
            })
        resolution_rows.append({"package": package_id, "features": sorted(features),
                                "dependencies": sorted(deps_rows, key=lambda item: (
                                    cast(str, item["package"]), cast(str, item["name"])))})
        package = package_by_id[package_id]
        manifest = package.get("manifest_path")
        name = package.get("name")
        version = package.get("version")
        source = package.get("source")
        if (not isinstance(manifest, str) or not isinstance(name, str) or not isinstance(version, str)
                or (source is not None and not isinstance(source, str))):
            raise LocalCoverageContextError("cargo_dependency_graph_invalid")
        manifest_path = Path(manifest)
        try:
            if (stat.S_ISLNK(manifest_path.lstat().st_mode)
                    or stat.S_ISLNK(manifest_path.parent.lstat().st_mode)):
                raise LocalCoverageContextError("cargo_dependency_source_symlink")
        except OSError as error:
            raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
        try:
            package_root = manifest_path.parent.resolve(strict=True)
            package_root.relative_to(repo_root)
            inside_repo = True
        except ValueError:
            inside_repo = False
        except OSError as error:
            raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
        if inside_repo:
            continue
        try:
            manifest_path.resolve(strict=True).relative_to(package_root)
        except (OSError, ValueError) as error:
            raise LocalCoverageContextError("cargo_dependency_source_unavailable") from error
        source_digest = _sha256((source or "path-dependency").encode())
        package_identity = {"name": name, "version": version, "sourceSha256": source_digest,
                            "rootPathSha256": _path_id(package_root)}
        external.setdefault(package_root, []).append(package_identity)
    sorted_external = sorted(external.items(), key=lambda item: str(item[0]))
    unseen_roots = [package_root for package_root, _ in sorted_external
                    if package_root not in dependency_digests]
    if len(unseen_roots) > 1:
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(coverage_dependency_tree._dependency_tree_digest, package_root)
                       for package_root in unseen_roots]
            try:
                unseen_digests = [future.result() for future in futures]
            except BaseException:
                for future in futures:
                    future.cancel()
                raise
    else:
        unseen_digests = [coverage_dependency_tree._dependency_tree_digest(package_root) for package_root in unseen_roots]
    computed_digests = dict(zip(unseen_roots, unseen_digests, strict=True))
    pending_records: dict[str, dict[str, object]] = {
        f"cargo-resolution:{label}": {
            "sha256": _sha256(_canonical(resolution_rows)), "size": len(resolution_rows),
        },
    }
    for package_root, identities in sorted_external:
        digest = dependency_digests.get(package_root)
        if digest is None:
            digest = computed_digests[package_root]
        tree_digest, entry_count, _ = digest
        for identity in identities:
            package_key = _sha256(_canonical(identity))
            pending_records[f"cargo-package:{label}:{package_key}"] = {
                "sha256": tree_digest, "entryCount": entry_count,
            }
    dependency_digests.update(computed_digests)
    records.update(pending_records)


def _record_cargo_dependencies(repo: Path, records: dict[str, dict[str, object]],
                               profile: dict[str, object] | None = None) -> None:
    host_output = coverage_host_files._run(["rustc", "-vV"])
    host = next((line.removeprefix("host: ") for line in host_output.splitlines()
                 if line.startswith("host: ")), "")
    if not host or any(character.isspace() for character in host):
        raise LocalCoverageContextError("rust_target_unavailable")
    resolved_domains: list[tuple[str, object]] = []
    metadata_seconds: dict[str, float] = {}
    for label, argv in _cargo_metadata_commands(repo, host):
        started = time.perf_counter()
        try:
            output = subprocess.run(argv, cwd=repo, text=True, capture_output=True,
                                    check=False, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise LocalCoverageContextError("cargo_dependency_metadata_unavailable") from error
        if output.returncode != 0:
            raise LocalCoverageContextError("cargo_dependency_metadata_unavailable")
        try:
            metadata = json.loads(output.stdout)
        except json.JSONDecodeError as error:
            raise LocalCoverageContextError("cargo_dependency_graph_invalid") from error
        metadata_seconds[label] = time.perf_counter() - started
        resolved_domains.append((label, metadata))

    dependency_digests: dict[Path, tuple[str, int, int]] = {}
    hash_started = time.perf_counter()
    for label, metadata in resolved_domains:
        _record_cargo_metadata(repo, label, metadata, records, dependency_digests)
    if profile is not None:
        profile["cargoMetadataSecondsByDomain"] = metadata_seconds
        profile["cargoDependencyHashSeconds"] = time.perf_counter() - hash_started
        profile["cargoDependencyRootCount"] = len(dependency_digests)
        profile["cargoDependencyEntryCount"] = sum(item[1] for item in dependency_digests.values())
        profile["cargoDependencyFileBytes"] = sum(item[2] for item in dependency_digests.values())

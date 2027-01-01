#!/usr/bin/env python3
"""Keep KRR's direct skrifa dependency aligned with its selected usvg policy."""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
_directory = str(Path(__file__).resolve().parent)
sys.path.insert(0, _directory)
try:
    from usvg_package_graph import (
        CommandRunner as CommandRunner, MANIFEST as MANIFEST,
        RESVG_PACKAGE_NAMES as RESVG_PACKAGE_NAMES, ROOT as ROOT,
        RUNTIME_PACKAGE as RUNTIME_PACKAGE, SKRIFA_PACKAGE as SKRIFA_PACKAGE,
        USVG_PACKAGE as USVG_PACKAGE, USVG_PACKAGE_NAMES as USVG_PACKAGE_NAMES,
        parse_cargo_command as parse_cargo_command, load_toml_parser,
    )
    from usvg_version_selection import (
        runtime_skrifa_requirement as runtime_skrifa_requirement,
        select_usvg_package as select_usvg_package, skrifa_requirement as skrifa_requirement,
        sync_manifest_text as sync_manifest_text,
    )
    from usvg_package_graph import _mapping, _metadata_indexes, _resolve_edges
    from usvg_version_selection import _caret_equivalent
    tomllib = load_toml_parser()
finally:
    sys.path.remove(_directory)


def _metadata(cargo: Sequence[str], runner: CommandRunner) -> Mapping[str, Any]:
    command = [*cargo, "metadata", "--format-version", "1"]
    result = runner(command, cwd=ROOT, check=True, capture_output=True, text=True)
    output = result.stdout
    if isinstance(output, bytes):
        output = output.decode("utf-8")
    try:
        parsed = json.loads(output)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError(f"cargo metadata returned invalid JSON: {error}") from error
    return _mapping(parsed, "response")


def _resolved_registry_skrifa(
    node: Mapping[str, Any],
    packages: Mapping[str, Mapping[str, Any]],
    nodes: Mapping[str, Mapping[str, Any]],
    parent_source: str,
) -> Mapping[str, Any]:
    dependency_ids = _resolve_edges(node, SKRIFA_PACKAGE)
    if len(dependency_ids) != 1:
        raise ValueError(f"expected one resolved normal {SKRIFA_PACKAGE} edge, found {len(dependency_ids)}")
    dependency_id = next(iter(dependency_ids))
    dependency = packages.get(dependency_id)
    if dependency is None or dependency_id not in nodes:
        raise ValueError("cargo metadata resolution is missing the selected skrifa package")
    source = dependency.get("source")
    if not isinstance(source, str) or not source.startswith("registry+") or source != parent_source:
        raise ValueError("resolved skrifa dependency uses a different or non-registry source")
    return dependency


def validate_resolution(metadata: Mapping[str, Any], expected_requirement: str) -> None:
    runtime, runtime_node, usvg, nodes = select_usvg_package(metadata)
    packages, _ = _metadata_indexes(metadata)
    usvg_id = usvg.get("id")
    if not isinstance(usvg_id, str):
        raise ValueError("selected usvg package has an invalid id")
    usvg_node = nodes.get(usvg_id)
    if usvg_node is None:
        raise ValueError("cargo metadata resolution is missing the selected usvg node")
    usvg_source = usvg.get("source")
    assert isinstance(usvg_source, str)
    usvg_skrifa = _resolved_registry_skrifa(usvg_node, packages, nodes, usvg_source)
    runtime_source = runtime.get("source")
    if runtime_source is not None:
        raise ValueError("KRR runtime package unexpectedly has a registry source")
    runtime_skrifa = _resolved_registry_skrifa(runtime_node, packages, nodes, usvg_source)
    if runtime_skrifa.get("id") != usvg_skrifa.get("id"):
        raise ValueError("KRR direct skrifa and selected usvg resolve to different package versions")
    if skrifa_requirement(usvg) != expected_requirement:
        raise ValueError("usvg skrifa requirement changed during resolution")
    if not _caret_equivalent(runtime_skrifa_requirement(runtime, usvg_source), expected_requirement):
        raise ValueError("KRR direct skrifa requirement does not match usvg's requirement")


def run_update(
    cargo: Sequence[str],
    runner: CommandRunner = subprocess.run,
    manifest_path: Path = MANIFEST,
) -> None:
    before = _metadata(cargo, runner)
    runtime, runtime_node, usvg, nodes = select_usvg_package(before)
    requirement = skrifa_requirement(usvg)
    manifest_text = manifest_path.read_text(encoding="utf-8")
    updated_text, changed = sync_manifest_text(manifest_text, requirement)

    packages, _ = _metadata_indexes(before)
    usvg_id = usvg.get("id")
    usvg_source = usvg.get("source")
    if not isinstance(usvg_id, str) or not isinstance(usvg_source, str):
        raise ValueError("selected usvg package has invalid metadata")
    usvg_node = nodes.get(usvg_id)
    if usvg_node is None:
        raise ValueError("cargo metadata resolution is missing the selected usvg node")
    usvg_skrifa = _resolved_registry_skrifa(usvg_node, packages, nodes, usvg_source)
    direct_skrifa = _resolved_registry_skrifa(runtime_node, packages, nodes, usvg_source)
    if changed:
        manifest_path.write_text(updated_text, encoding="utf-8")
    if changed or direct_skrifa.get("id") != usvg_skrifa.get("id"):
        old_version = direct_skrifa.get("version")
        if not isinstance(old_version, str):
            raise ValueError("currently resolved KRR skrifa package has an invalid version")
        runner([*cargo, "update", "-p", f"{SKRIFA_PACKAGE}@{old_version}"], cwd=ROOT, check=True)

    after = _metadata(cargo, runner)
    validate_resolution(after, requirement)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cargo", required=True, help="cargo command, including an optional wrapper")
    args = parser.parse_args(argv)
    try:
        cargo = parse_cargo_command(args.cargo)
        run_update(cargo)
    except ValueError as error:
        print(f"usvg/skrifa compatibility update failed: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"usvg/skrifa compatibility update failed: {shlex.join(error.cmd)}", file=sys.stderr)
        return error.returncode or 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

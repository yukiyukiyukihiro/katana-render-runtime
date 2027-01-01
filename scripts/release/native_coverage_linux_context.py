#!/usr/bin/env python3
"""Collect the bounded Linux execution context used by KRR coverage reuse."""
from __future__ import annotations
import linux_coverage_environment
import linux_coverage_files

import json
import os
import platform
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
import native_coverage_result as coverage_result
from linux_coverage_environment import (
    _command_path as _command_path, _font_inventory_digest as _font_inventory_digest,
    _fontconfig_config_paths as _fontconfig_config_paths,
    _record_llvm_version as _record_llvm_version, _record_tools as _record_tools,
    _validate_environment as _validate_environment,
)
from linux_coverage_files import (
    EXTRA_TOOLS as EXTRA_TOOLS, FIXED_ENV as FIXED_ENV, FONT_PACKAGES as FONT_PACKAGES,
    LinuxCoverageContextError as LinuxCoverageContextError,
    OPAQUE_VERSION_MAX_BYTES as OPAQUE_VERSION_MAX_BYTES, SAFE_SUMMARY_RE as SAFE_SUMMARY_RE,
    SCHEMA as SCHEMA, UNSUPPORTED_OVERRIDES as UNSUPPORTED_OVERRIDES,
    VERSION_RE as VERSION_RE, _file_digest as _file_digest, _record_tree as _record_tree,
    _safe_text as _safe_text, _version as _version,
)
from linux_coverage_environment import (
    _record_environment, _record_fontconfig_closure, _record_runtime_configs,
)
from linux_coverage_files import _run, _sha256


def _record_fonts(records: dict[str, str]) -> None:
    output = _run(["fc-list", "--format", "%{family}\t%{style}\t%{index}\t%{file}\n"])
    records["fonts:inventory"] = _font_inventory_digest(output, records)
    for family in ("sans-serif", "serif", "monospace"):
        match = _run(["fc-match", "--format", "%{family}\t%{style}\t%{index}\t%{file}", family])
        fields = match.split("\t", 3)
        if len(fields) != 4 or not fields[3]:
            raise LinuxCoverageContextError("fontconfig family resolution is incomplete")
        matched_path = Path(fields[3])
        matched_sha = _sha256(linux_coverage_files._file_digest(matched_path, records, f"font-match:{family}"))
        records[f"font-match-result:{family}"] = _sha256("\t".join((*fields[:3], matched_sha)).encode())


def collect_font_inventory() -> tuple[str, int]:
    """Return the validated Linux font/fontconfig inventory digest and count."""
    records: dict[str, str] = {}
    _record_fontconfig_closure(records)
    _record_fonts(records)
    return _sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()), len(records)


def _record_rust_toolchain(records: dict[str, str]) -> Path:
    active = _run(["rustup", "show", "active-toolchain"])
    if not re.fullmatch(r"stable-[A-Za-z0-9_]+-unknown-linux-gnu(?: \(default\))?", active):
        raise LinuxCoverageContextError("Rustup active toolchain is outside the reviewed stable profile")
    components = _run(["rustup", "component", "list", "--installed"])
    if not any(line.startswith("llvm-tools-") and line.endswith("-unknown-linux-gnu")
               for line in components.splitlines()):
        raise LinuxCoverageContextError("Rustup LLVM tools component is unavailable")
    verbose = _run(["rustc", "-vV"])
    host = re.search(r"^host: ([A-Za-z0-9_-]+)$", verbose, re.M)
    sysroot = _run(["rustc", "--print", "sysroot"])
    if host is None:
        raise LinuxCoverageContextError("Rust compiler host identity is unavailable")
    for name in ("rustc", "cargo"):
        selected = Path(_run(["rustup", "which", name]))
        linux_coverage_files._file_digest(selected, records, f"rustup-selected:{name}")
    tool_dir = Path(sysroot) / "lib/rustlib" / host.group(1) / "bin"
    for name in ("llvm-cov", "llvm-profdata"):
        linux_coverage_files._file_digest(tool_dir / name, records, f"rustup-llvm:{name}")
    records["rustup:active"] = _sha256(active.encode())
    records["rustup:components"] = _sha256(components.encode())
    records["rustup:host"] = _sha256(host.group(1).encode())
    return tool_dir / "llvm-cov"


def _opaque_version_digest(version: str, label: str) -> str:
    normalized = version.strip()
    encoded = normalized.encode()
    if not encoded or len(encoded) > OPAQUE_VERSION_MAX_BYTES or any(byte < 0x20 or byte > 0x7E for byte in encoded):
        raise LinuxCoverageContextError(f"{label} version is invalid")
    return _sha256(encoded)


def _record_packages(repo: Path, records: dict[str, str]) -> None:
    for package in FONT_PACKAGES:
        version = _run(["dpkg-query", "-W", "-f=${Version}", package])
        records[f"package:{package}"] = _opaque_version_digest(version, "package")
    dot = linux_coverage_environment._command_path("dot")
    linux_coverage_files._file_digest(dot, records, "graphviz:dot")
    records["graphviz:version"] = _sha256(_run(["dot", "-V"]).encode())
    cache_dir = _run(["bash", str(repo / "scripts/plantuml/cache-dir.sh")])
    try:
        justfile = (repo / "Justfile").read_text()
    except OSError as error:
        raise LinuxCoverageContextError("PlantUML repository pin is unavailable") from error
    versions = re.findall(r'^PLANTUML_JAR_VERSION := "([^"]+)"$', justfile, re.M)
    if len(versions) != 1:
        raise LinuxCoverageContextError("PlantUML version pin is unavailable")
    jar = Path(cache_dir) / versions[0] / "plantuml.jar"
    try:
        jar_bytes = jar.read_bytes()
        checksum_manifest = (repo / "crates/katana-render-runtime/vendor/plantuml" / versions[0] / "plantuml.jar.sha256").read_text()
    except OSError as error:
        raise LinuxCoverageContextError("PlantUML runtime is unavailable") from error
    expected = re.findall(r"^([0-9a-f]{64})  plantuml\.jar$", checksum_manifest, re.M)
    if len(expected) != 1 or _sha256(jar_bytes) != expected[0]:
        raise LinuxCoverageContextError("PlantUML runtime differs from the repository checksum pin")
    records["plantuml:version"] = versions[0]
    records["plantuml:jar"] = _sha256(jar_bytes)


def _environment_hash(records: Mapping[str, str]) -> str:
    encoded = json.dumps(dict(sorted(records.items())), sort_keys=True, separators=(",", ":")).encode()
    return _sha256(encoded)


def collect_context(repo: Path, env: Mapping[str, str] | None = None, *, system: str | None = None,
                    machine: str | None = None) -> coverage_result.JsonObject:
    """Collect the supported GitHub-hosted Linux context without exposing host paths."""
    environment = os.environ if env is None else env
    profile = _validate_environment(environment, system or platform.system(), machine or platform.machine())
    workflow_sha = environment["GITHUB_WORKFLOW_SHA"]
    if coverage_result.COMMIT_RE.fullmatch(workflow_sha) is None:
        raise LinuxCoverageContextError("workflow identity is invalid")
    root = repo.resolve(strict=True)
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, text=True, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise LinuxCoverageContextError("tested source identity is unavailable") from error
    tested_sha = head.stdout.strip()
    coverage_result._verify_tested_source(root, tested_sha)
    records: dict[str, str] = {}
    _record_environment(environment, records)
    try:
        _record_runtime_configs(root, records, environment)
        _record_fonts(records)
        _record_packages(root, records)
        llvm_cov = _record_rust_toolchain(records)
        tools = _record_tools(records, llvm_cov)
    except OSError as error:
        raise LinuxCoverageContextError("Linux runtime identity could not be read") from error
    result: coverage_result.JsonObject = {
        "schema": SCHEMA, "testedSha": tested_sha, "workflowSha": workflow_sha,
        "profile": {**profile, "environmentSha256": _environment_hash(records)}, "tools": tools,
    }
    parsed = coverage_result.parse_coverage_context(result)
    coverage_result._verify_tested_source(root, tested_sha)
    return parsed


def main() -> int:
    try:
        result = collect_context(Path.cwd())
    except (OSError, coverage_result.CoverageResultError, LinuxCoverageContextError) as error:
        print(f"coverage context: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""独立source admissionから一回の管理済みCLI build receiptを生成する。"""
from __future__ import annotations

import argparse
import json
import secrets
import shutil
import sys
import time
from pathlib import Path
from native_cli_build_bindings import construct_bindings
import cargo_capacity_guard_native_cli_observation as guard
from native_guard_inputs import GUARD_CODE
from cargo_capacity_guard import JsonObject, _array, _object, _text
import produce_html_performance_evidence as owner
from native_cli_preflight import (
    _capacity_preflight as _capacity_preflight,
    _prebuild_rust_facts_host as _prebuild_rust_facts_host,
)
from native_cli_observation_result import completed_observation as completed_observation


def validate_build_admission(root: Path, environment: dict[str, str]) -> guard.Admission:
    command = [*guard.cargo_proxy_command(environment), *guard.BUILD_FLAGS]
    return guard.validate_request(root, command, environment)


def _cleanup_failed_attempt(root: Path, attempt: Path) -> None:
    """Remove only this producer-owned attempt; never touch bound inputs or target."""
    managed_root = (root / "tmp/native-cli-managed-build").resolve()
    try:
        if attempt.parent.resolve() != managed_root or attempt.name != attempt.name.lower():
            return
        if len(attempt.name) != 64 or any(char not in "0123456789abcdef" for char in attempt.name):
            return
        shutil.rmtree(attempt)
    except OSError:
        # Preserve the original producer failure; the owner can inspect this attempt explicitly.
        print("native CLI build attempt cleanup failed", file=sys.stderr)
        return


def _produce_attempt(root: Path, expected_source: Path, expected_sha: str, registry: Path,
                     registry_sha: str, cargo: Path, rustc: Path, runtime: Path,
                     attempt: Path, nonce: str) -> Path:
    bindings = construct_bindings(root, attempt, expected_source, expected_sha, registry, registry_sha, cargo, rustc)
    initial = bindings.snapshot()
    _capacity_preflight(bindings, root, attempt)
    host_prebuild = _prebuild_rust_facts_host(bindings)
    host_receipt = guard.file_record(root / "tmp/quality/rust-facts-host/current/receipt.json")
    initial_just_queries = bindings.just_resolution_queries
    bindings = construct_bindings(root, attempt, expected_source, expected_sha, registry, registry_sha, cargo, rustc)
    after_preflight = bindings.snapshot()
    for key in ("source", "tools", "toolLaunchers", "control", "environment", "environmentSha256",
                "toolchainFiles", "toolchainAbsent"):
        guard.require(after_preflight[key] == initial[key], "inputs changed during capacity preflight: " + key)
    before = after_preflight
    source_files = [_object(row, "source pin") for row in _array(before["source"], "source pins")]
    source_manifest = guard.exclusive_json(attempt / "source-manifest.json", bindings.expected)
    runtime_pin = guard.file_record(runtime)
    guard.require(runtime_pin in source_files, "selected runtime absent from admitted source")
    rtk = _text(bindings.tools["rtk"]["path"], "RTK path")
    just = _text(bindings.tool_launchers["just"]["path"], "Just launcher path")
    probes: list[JsonObject] = []
    for number, (name, flags) in enumerate((("cargo", ["--version"]), ("rustc", ["-Vv"])), 3):
        probe = bindings.run([rtk, "proxy", _text(bindings.tool_launchers[name]["path"], name), *flags],
                             "tool-query", f"probe-{number}-{name}")
        probes.append({"observation": probe.observation, "lifecycle": probe.lifecycle})
    cargo_launcher = _text(bindings.tool_launchers["cargo"]["path"], "Cargo launcher path")
    metadata_run = bindings.run([rtk, "proxy", cargo_launcher,
                                 "metadata", "--frozen", "--format-version", "1",
                                 "--no-deps", "--manifest-path", str(root / "Cargo.toml")],
                                "metadata", "probe-5-cargo-metadata")
    metadata_record = dict(metadata_run.observation)
    for key in ("stdout", "stderr"):
        pin = guard.validate_record(metadata_record[key])
        destination = attempt / ("metadata.json" if key == "stdout" else "metadata.stderr.raw")
        with destination.open("xb") as handle:
            handle.write(Path(_text(pin["path"], "metadata raw path")).read_bytes())
        metadata_record[key] = guard.file_record(destination)
    metadata_pin = _object(metadata_record["stdout"], "metadata stdout")
    metadata_observation = guard.exclusive_json(attempt / "metadata-observation.json", metadata_record)
    metadata = guard.parse_json((attempt / "metadata.json").read_bytes())
    packages = [_object(item, "metadata package") for item in _array(metadata["packages"], "packages")]
    selected = [item for item in packages if item.get("name") == "katana-render-runtime-cli"]
    guard.require(len(selected) == 1, "CLI metadata package must be unique")
    package = selected[0]
    issued = time.monotonic_ns()
    request: JsonObject = {"schema": guard.REQUEST_SCHEMA, "attemptToken": nonce, "cwd": str(root),
        "target": str(root / "target"), "binaryPath": str(root / "target/debug/krr"),
        "issuedMonotonicNs": str(issued), "expiresMonotonicNs": str(issued + guard.REQUEST_TTL_NS),
        "cargo": bindings.tools["cargo"], "rustc": bindings.tools["rustc"],
        "cargoLauncher": bindings.tool_launchers["cargo"],
        "rustcLauncher": bindings.tool_launchers["rustc"], "sourceManifest": source_manifest,
        "sourceDigest": bindings.expected["digest"], "metadata": metadata_pin,
        "metadataObservation": metadata_observation,
        "expectedPackage": {"id": package["id"], "name": package["name"], "manifestPath": package["manifest_path"]},
        "expectedTarget": {"name": "krr", "kind": ["bin"],
                           "srcPath": str(root / "crates/katana-render-runtime-cli/src/main.rs")},
        "environment": bindings.child_environment,
        "environmentSha256": guard.environment_digest(bindings.child_environment),
        "guardCodePins": [guard.file_record(root / "scripts/build" / name) for name in GUARD_CODE],
        "capacityAdmission": bindings.capacity}
    request_pin = guard.exclusive_json(attempt / "request.json", request)
    child = {**bindings.child_environment, guard.REQUEST_ENV: str(attempt / "request.json"),
             guard.REQUEST_SHA_ENV: _text(request_pin["sha256"], "request SHA")}
    admission = validate_build_admission(root, child)
    guard.require(bindings.snapshot() == before, "inputs changed before sole build")
    outer_environment = {**bindings.environment, guard.REQUEST_ENV: str(attempt / "request.json"),
                         guard.REQUEST_SHA_ENV: _text(request_pin["sha256"], "request SHA")}
    build = bindings.run([rtk, "proxy", just, "krr-build"],
                         "build", "probe-6-native-cli-build", environment=outer_environment)
    observation_pin = guard.file_record(attempt / "observation.json")
    observation = guard.parse_json((attempt / "observation.json").read_bytes())
    lifecycle = guard.parse_json(Path(_text(build.lifecycle["path"], "build lifecycle")).read_bytes())
    completed_observation(observation, {**request, "requestPin": request_pin}, build.observation, lifecycle, admission)
    guard.require(observation["ownedCargo"] != metadata_record
                  and _object(observation["ownedCargo"], "Cargo")["pid"] != metadata_record["pid"],
                  "metadata and build Cargo PID differ")
    after = bindings.snapshot()
    guard.require(before == after, "inputs changed after outer group closure")
    binary = guard.identity(root / "target/debug/krr")
    guard.require(binary == observation["binaryAfter"], "binary changed after guard observation")
    frozen_path = attempt / "frozen" / "krr"
    frozen_sha = owner.freeze_binary(root / "target/debug/krr", frozen_path)
    guard.require(guard.identity(root / "target/debug/krr") == binary,
                  "binary changed during freeze")
    frozen = guard.identity(frozen_path)
    guard.require(frozen_sha == binary["sha256"] == frozen["sha256"]
                  and binary["size"] == frozen["size"], "frozen binary differs")
    receipt = {"schema": "krr-native-cli-managed-build-v4", "status": "completed", "accepted": True, "attemptToken": nonce,
        "cwd": str(root), "expectedSource": guard.file_record(expected_source),
        "expectedProtectedRegistry": guard.file_record(registry), "request": request_pin,
        "capacityPreflight": guard.file_record(attempt / "capacity-preflight.json"),
        "observation": observation_pin, "metadataLifecycle": metadata_run.lifecycle,
        "hostPrebuild": {"observation": host_prebuild.observation, "lifecycle": host_prebuild.lifecycle,
                         "receipt": host_receipt},
        "buildLifecycle": build.lifecycle, "buildObservation": build.observation,
        "snapshotBefore": before, "snapshotAfter": after, "binary": binary,
        "frozenBinary": frozen, "frozenFrom": binary,
        "runtimeAssetPins": [runtime_pin], "toolProbes": probes,
        "justResolutionQueries": initial_just_queries + bindings.just_resolution_queries,
        "scope": {"sourceEndpointsOnly": True, "effectiveCompilerReadsProved": False,
                  "registryAtomicityProved": False, "installedDependencyClosureProved": False, "descendantClosureProved": False}}
    output = attempt / "receipt.json"
    guard.exclusive_json(output, receipt)
    return output


def produce(root: Path, expected_source: Path, expected_sha: str, registry: Path,
            registry_sha: str, cargo: Path, rustc: Path, runtime: Path) -> Path:
    nonce = secrets.token_hex(32)
    attempt = root / "tmp/native-cli-managed-build" / nonce
    attempt.mkdir(parents=True, exist_ok=False)
    try:
        return _produce_attempt(root, expected_source, expected_sha, registry, registry_sha,
                                cargo, rustc, runtime, attempt, nonce)
    except BaseException:
        _cleanup_failed_attempt(root, attempt)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "expected-source", "protected-registry", "cargo", "rustc", "runtime"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-source-sha256", required=True)
    parser.add_argument("--protected-registry-sha256", required=True)
    args = parser.parse_args()
    output = produce(args.root, args.expected_source, args.expected_source_sha256,
                     args.protected_registry, args.protected_registry_sha256, args.cargo, args.rustc, args.runtime)
    print(json.dumps({"receipt": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from verify_html_performance_evidence import (
    ExpectedBuild, FileReader, HARNESS_ROOT, JsonObject, _array,
    _canonical_build_path, _integer, _object, _objects, _recorded_capacity_state,
    _text, cargo_build_artifacts, digest, records_map, require, sha256, unique_object,
    validate_guarded_build_argv,
)


def _validate_transported_candidate_body(
    bundle: FileReader, proof_path: Path, proof: JsonObject, head: str,
    records: dict[str, tuple[str, int]], logical_root: Path, controller_root: Path, lock_sha: str,
) -> JsonObject:
    snapshot_ref = _object(proof.get("sourceSnapshotRef"), "remote source snapshot")
    snapshot = bundle.json(snapshot_ref)
    rows = _array(snapshot.get("records"), "remote source records")
    require(records_map(rows) == records
            and snapshot.get("digest") == hashlib.sha256(json.dumps(
                rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
            "remote candidate source snapshot differs")
    require(proof.get("lockSha256") == lock_sha
            and records.get(HARNESS_ROOT + "Cargo.lock", (None,))[0] == lock_sha,
            "remote candidate lock differs")
    logical_harness = logical_root / HARNESS_ROOT.rstrip("/")
    for name in ("cargo", "rustc"):
        launcher = _object(proof.get(name + "Launcher"), "remote tool launcher")
        executable = _object(proof.get(name + "Executable"), "remote tool executable")
        _canonical_build_path(launcher.get("path"), "remote tool launcher")
        dispatcher = {"path": launcher.get("resolvedPath"), "sha256": launcher.get("sha256")}
        bundle.file(dispatcher)
        bundle.file(executable)
        require(bool(_array(launcher.get("resolutionArgv"), "remote tool resolution argv"))
                or launcher.get("path") == launcher.get("resolvedPath"), "remote tool resolution differs")
    digest(proof.get("buildEnvironmentSha256"))
    versions = _object(proof.get("toolVersions"), "remote tool versions")
    require(all(_text(versions.get(name), "remote tool version").startswith(name + " ")
                for name in ("cargo", "rustc")), "remote tool versions differ")
    for config in _objects(proof.get("cargoConfigPins"), "remote Cargo configuration pins"):
        bundle.file(config)
    raw_pins = _objects(proof.get("rawPins"), "remote raw build pins")
    raw = {Path(_text(pin.get("path"), "remote raw path")).name: bundle.file(pin) for pin in raw_pins}
    require(len(raw) == len(raw_pins) and {"metadata.json", "cargo.jsonl", "guard-cargo.stderr"} <= set(raw),
            "remote build raw inputs differ")
    metadata = _object(json.loads(raw["metadata.json"].read_text(), object_pairs_hook=unique_object),
                       "remote Cargo metadata")
    packages = _objects(metadata.get("packages"), "remote Cargo packages")
    harness = _object(proof.get("expectedHarness"), "remote expected harness")
    runtime = dict(_object(proof.get("expectedRuntime"), "remote expected runtime"))
    features = runtime.pop("resolvedFeatures", None)
    require(metadata.get("version") == 1 and metadata.get("workspace_root") == str(logical_harness)
            and metadata.get("target_directory") == str(controller_root / "target")
            and sum(package == harness for package in packages) == 1
            and sum(package == runtime for package in packages) == 1
            and harness.get("name") == "krr-html-performance-harness"
            and harness.get("manifest_path") == str(logical_harness / "Cargo.toml")
            and harness.get("source") is None
            and runtime.get("name") == "katana-render-runtime"
            and runtime.get("manifest_path") == str(logical_root / "crates/katana-render-runtime/Cargo.toml")
            and runtime.get("source") is None, "remote Cargo package identity differs")
    harness_id = _text(harness.get("id"), "remote harness package ID")
    runtime_id = _text(runtime.get("id"), "remote runtime package ID")
    resolve = _object(metadata.get("resolve"), "remote Cargo resolution")
    nodes = _objects(resolve.get("nodes"), "remote Cargo nodes")
    roots = [node for node in nodes if node.get("id") == harness_id]
    runtime_nodes = [node for node in nodes if node.get("id") == runtime_id]
    require(metadata.get("workspace_members") == [harness_id] and resolve.get("root") == harness_id
            and len(roots) == len(runtime_nodes) == 1 and roots[0].get("features") == ["candidate"]
            and runtime_nodes[0].get("features") == features,
            "remote Cargo feature resolution differs")
    dependencies = _objects(roots[0].get("deps"), "remote harness dependencies")
    arms = [item for item in dependencies if item.get("name") in {"baseline", "candidate"}]
    require(len(arms) == 1 and arms[0].get("name") == "candidate" and arms[0].get("pkg") == runtime_id,
            "remote Cargo runtime selection differs")
    resolved_runtime = dict(runtime)
    resolved_runtime["resolvedFeatures"] = features
    binary, artifacts = cargo_build_artifacts(raw["cargo.jsonl"].read_bytes(),
                                               ExpectedBuild(harness, resolved_runtime, "candidate"),
                                               controller_root / "target")
    require(artifacts == _object(proof.get("artifacts"), "remote build artifacts"),
            "remote Cargo artifacts differ")
    selected = _object(proof.get("selectedBinary"), "remote selected binary")
    frozen = _object(proof.get("frozenBinary"), "remote frozen binary")
    require(_canonical_build_path(selected.get("path"), "remote selected binary") == binary
            and selected.get("sha256") == frozen.get("sha256"), "remote selected binary differs")
    bundle.file(frozen)
    python = _object(proof.get("guardPython"), "remote guard Python")
    bundle.file(python.get("executable"))
    argv = [_text(item, "remote build argv") for item in _array(proof.get("argv"), "remote build argv")]
    lifecycle = bundle.json(proof.get("guardLifecycleRef"))
    identity = _object(lifecycle.get("identity"), "remote guard identity")
    pid = _integer(identity.get("pid"), "remote guard pid")
    require(pid > 0 and identity.get("sessionId") == pid and identity.get("processGroupId") == pid
            and lifecycle.get("schema") == "krr-performance-command-lifecycle-v1"
            and lifecycle.get("role") == "build" and lifecycle.get("cwd") == str(controller_root)
            and lifecycle.get("argv") == argv and lifecycle.get("exitCode") == 0
            and lifecycle.get("groupClosed") is True and lifecycle.get("rawFdsClosed") is True
            and lifecycle.get("failure") is None and lifecycle.get("cleanupFailure") is None,
            "remote guard lifecycle differs")
    lifecycle_raw = _objects(lifecycle.get("raw"), "remote guard raw files")
    require(len(lifecycle_raw) == 2 and all(sha256(bundle.file(pin)) == sha256(raw[name])
            for pin, name in zip(lifecycle_raw, ("cargo.jsonl", "guard-cargo.stderr"), strict=True)),
            "remote guard raw files differ")
    capacity_input = bundle.json(proof.get("capacityInputRef"))
    state, state_sha = _recorded_capacity_state(bundle, capacity_input)
    registry = bundle.json(capacity_input.get("protectedRegistryRef"))
    protected = [_text(row.get("path"), "remote protected path")
                 for row in _objects(registry.get("refs"), "remote protected refs")]
    require(registry.get("schema") == "krr-protected-refs-successor-v1"
            and _integer(registry.get("physicalRefCount"), "remote protected count") == len(protected)
            and bool(protected) and len(set(protected)) == len(protected), "remote protected refs differ")
    cargo = _object(proof.get("cargoLauncher"), "remote Cargo launcher")
    validate_guarded_build_argv(argv, controller_root, logical_harness,
                                _canonical_build_path(cargo.get("path"), "remote Cargo launcher"),
                                "candidate", state, state_sha, protected,
                                guard_python=_canonical_build_path(python.get("launcher"), "remote Python launcher"))
    return {"head": head, "binarySha256": _text(frozen.get("sha256"), "remote binary SHA"),
            "sourceSnapshotSha256": _text(snapshot_ref.get("sha256"), "remote snapshot SHA"),
            "buildArtifactSha256": sha256(proof_path), "lockSha256": lock_sha,
            "cargoExecutableSha256": _text(_object(proof.get("cargoExecutable"), "Cargo executable").get("sha256"), "Cargo SHA"),
            "rustcExecutableSha256": _text(_object(proof.get("rustcExecutable"), "Rustc executable").get("sha256"), "Rustc SHA"),
            "buildEnvironmentSha256": proof["buildEnvironmentSha256"], "toolVersions": proof["toolVersions"],
            "cargoConfigPins": proof["cargoConfigPins"], "cargoLauncher": proof["cargoLauncher"],
            "rustcLauncher": proof["rustcLauncher"], "guardPython": proof["guardPython"]}

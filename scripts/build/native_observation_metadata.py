from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from cargo_capacity_guard import (
    JsonObject, _array, _integer, _object, _text,
    _cargo_configuration,
)
from native_observation_files import canonical, decimal, environment_record, policy, validate_record
from native_observation_format import digest, exact, parse_json, require


@dataclass(frozen=True)
class Admission:
    request: JsonObject
    request_pin: JsonObject
    attempt: Path
    environment: dict[str, str]
    source: list[JsonObject]
    protected: list[str]
    state: Path
    state_sha256: str
    expected_features: tuple[str, ...]


def validate_metadata(request: JsonObject, root: Path, attempt: Path) -> tuple[str, ...]:
    package = exact(request["expectedPackage"], {"id", "name", "manifestPath"}, "expected package")
    target = exact(request["expectedTarget"], {"name", "kind", "srcPath"}, "expected target")
    require(bool(_text(package["id"], "package id")), "empty package id")
    require(package["name"] == "katana-render-runtime-cli"
            and package["manifestPath"] == str(root / "crates/katana-render-runtime-cli/Cargo.toml"),
            "expected package differs")
    require(target == {"name": "krr", "kind": ["bin"],
                       "srcPath": str(root / "crates/katana-render-runtime-cli/src/main.rs")},
            "expected target differs")
    metadata_pin = validate_record(request["metadata"])
    observation_pin = validate_record(request["metadataObservation"])
    for pin in (metadata_pin, observation_pin):
        require(Path(_text(pin["path"], "metadata path")).parent == attempt, "metadata outside attempt")
    metadata = parse_json(Path(_text(metadata_pin["path"], "metadata path")).read_bytes())
    require(_integer(metadata.get("version"), "metadata version") == 1
            and metadata.get("workspace_root") == str(root)
            and metadata.get("target_directory") == str(root / "target"), "metadata workspace differs")
    packages = [_object(item, "metadata package") for item in _array(metadata.get("packages"), "packages")]
    ids = [_text(item.get("id"), "package id") for item in packages]
    require(len(ids) == len(set(ids)), "duplicate metadata package id")
    selected = [item for item in packages if item.get("name") == package["name"]
                or item.get("id") == package["id"] or item.get("manifest_path") == package["manifestPath"]]
    require(len(selected) == 1, "CLI metadata package is not unique")
    selected_package = selected[0]
    require(all(selected_package.get(key) == package[expected] for key, expected in
                (("id", "id"), ("name", "name"), ("manifest_path", "manifestPath"))), "CLI metadata differs")
    metadata_features = _object(selected_package.get("features"), "CLI metadata features")
    manifest_features = _object(_cargo_configuration(root / "crates/katana-render-runtime-cli/Cargo.toml").get("features", {}),
                                "CLI manifest features")
    require(metadata_features == manifest_features == {}, "current CLI must have no package features")
    targets = [_object(item, "metadata target") for item in _array(selected_package.get("targets"), "targets")]
    selected_targets = [item for item in targets if item.get("name") == "krr"]
    require(len(selected_targets) == 1 and selected_targets[0].get("kind") == ["bin"]
            and selected_targets[0].get("src_path") == target["srcPath"], "CLI metadata target differs")
    observation = parse_json(Path(_text(observation_pin["path"], "metadata observation path")).read_bytes())
    exact(observation, {"argv", "stdout", "stderr", "label", "cwd", "attemptToken", "environment",
                        "environmentSha256", "pid", "actualExit", "startedNs", "endedNs", "reaped", "errors"},
          "metadata observation")
    argv = [_text(item, "metadata argv") for item in _array(observation["argv"], "metadata argv")]
    environment = environment_record(request["environment"])
    rtk = shutil.which("rtk", path=environment.get("PATH"))
    require(rtk is not None and len(argv) == 10 and Path(argv[0]).resolve() == Path(rtk).resolve()
            and argv[1:] == ["proxy", _object(request["cargoLauncher"], "Cargo launcher")["path"],
                             "metadata", "--frozen", "--format-version", "1",
                             "--no-deps", "--manifest-path", str(root / "Cargo.toml")], "metadata argv differs")
    require(canonical(argv[0], regular=True).stat().st_mode & 0o111 != 0, "metadata RTK is not executable")
    require(re.fullmatch(r"probe-[1-9][0-9]*-cargo-metadata", _text(observation["label"], "probe label"))
            is not None, "metadata label differs")
    require(observation["cwd"] == str(root) and observation["attemptToken"] == request["attemptToken"]
            and observation["environment"] == request["environment"]
            and observation["environmentSha256"] == request["environmentSha256"]
            and _integer(observation["pid"], "metadata pid") > 0
            and _integer(observation["actualExit"], "metadata exit") == 0
            and decimal(observation["endedNs"], "metadata ended ns") >= decimal(observation["startedNs"], "metadata started ns")
            and observation["reaped"] is True and observation["errors"] == [], "metadata process proof differs")
    require(validate_record(observation["stdout"]) == metadata_pin, "metadata stdout differs")
    stderr = validate_record(observation["stderr"])
    require(Path(_text(stderr["path"], "metadata stderr")).parent == attempt, "metadata stderr outside attempt")
    return ()


def request_shapes(request: JsonObject) -> None:
    for key in ("cwd", "target", "binaryPath", "issuedMonotonicNs", "expiresMonotonicNs"):
        _text(request[key], key)
    for key in ("attemptToken", "sourceDigest", "environmentSha256"):
        digest(request[key])
    exact(request["expectedPackage"], {"id", "name", "manifestPath"}, "expected package")
    exact(request["expectedTarget"], {"name", "kind", "srcPath"}, "expected target")
    environment_record(request["environment"])
    admission = exact(request["capacityAdmission"], {"state", "protectedRegistry", "refs", "capacityPolicy",
                      "environmentValue", "environmentSha256"}, "capacity admission")
    exact(admission["capacityPolicy"], set(policy(Path(_text(request["target"], "target")))), "capacity policy")
    for name in ("cargo", "rustc"):
        launcher = exact(request[name + "Launcher"],
                         {"path", "resolvedPath", "sha256", "resolutionArgv"}, name + " launcher")
        _text(launcher["path"], name + " launcher path")
        _text(launcher["resolvedPath"], name + " launcher target")
        digest(launcher["sha256"])
        require(_array(launcher["resolutionArgv"], name + " launcher resolution")
                == [launcher["resolvedPath"], "which", name], name + " Rustup resolver argv differs")
    pins = [request[key] for key in ("cargo", "rustc", "sourceManifest", "metadata", "metadataObservation")]
    pins += _array(request["guardCodePins"], "guard code pins")
    pins += [admission[key] for key in ("state", "protectedRegistry")]
    for value in pins:
        row = exact(value, {"path", "sha256", "size"}, "file record")
        _text(row["path"], "file path")
        digest(row["sha256"])
        require(_integer(row["size"], "file size") >= 0, "negative file size")
    for value in _array(admission["refs"], "protected refs"):
        row = exact(value, {"path", "sha256", "size", "dev", "ino", "mode"}, "protected identity")
        _text(row["path"], "protected path")
        digest(row["sha256"])
        for key in ("size", "dev", "ino", "mode"):
            require(_integer(row[key], "protected " + key) >= 0, "negative protected identity")

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import BinaryIO
from cargo_capacity_guard import (
    JsonObject, _array, _object, _text,
)
from native_observation_files import canonical, file_record
from native_observation_format import exact, parse_json, require
from native_observation_launcher import validate_rust_tool_launcher
from native_observation_metadata import Admission


def validate_cli_artifact_configuration(artifact: JsonObject, expected_features: tuple[str, ...]) -> None:
    features = [_text(item, "CLI artifact feature") for item in _array(artifact.get("features"), "CLI artifact features")]
    require(len(features) == len(set(features)) and set(features) == set(expected_features),
            "CLI artifact feature set differs from metadata/manifest")
    profile = exact(artifact.get("profile"),
                    {"opt_level", "debuginfo", "debug_assertions", "overflow_checks", "test"}, "CLI artifact profile")
    require(_text(profile["opt_level"], "artifact optimization level") in {"0", "1", "2", "3", "s", "z"},
            "artifact optimization level invalid")
    debug = profile["debuginfo"]
    require(debug is None or type(debug) is int and debug in (0, 1, 2)
            or isinstance(debug, str) and debug in {"line-directives-only", "line-tables-only"},
            "artifact debug information level invalid")
    for field in ("debug_assertions", "overflow_checks", "test"):
        require(isinstance(profile[field], bool), "artifact profile " + field + " must be boolean")
    require(profile["test"] is False, "CLI artifact must not use a test profile")


def cargo_events(raw: bytes, admission: Admission) -> tuple[JsonObject, JsonObject]:
    events = [parse_json(line) for line in raw.splitlines() if line.strip()]
    require(bool(events), "Cargo artifact stream empty")
    for event in events:
        _text(event.get("reason"), "Cargo event reason")
    finished = [event for event in events if event["reason"] == "build-finished"]
    require(len(finished) == 1 and events[-1] == finished[0] and finished[0].get("success") is True,
            "Cargo build-finished is missing, duplicate, failed or nonterminal")
    package = _object(admission.request["expectedPackage"], "expected package")
    target = _object(admission.request["expectedTarget"], "expected target")
    selected = [event for event in events if event["reason"] == "compiler-artifact"
                and event.get("package_id") == package["id"]
                and _object(event.get("target"), "artifact target").get("name") == target["name"]]
    require(len(selected) == 1, "expected CLI artifact must be unique")
    artifact = selected[0]
    actual_target = _object(artifact["target"], "artifact target")
    require(actual_target.get("kind") == ["bin"] and actual_target.get("src_path") == target["srcPath"]
            and artifact.get("executable") == admission.request["binaryPath"]
            and isinstance(artifact.get("fresh"), bool), "CLI artifact identity differs")
    validate_cli_artifact_configuration(artifact, admission.expected_features)
    filenames = [_text(item, "artifact filename") for item in _array(artifact.get("filenames"), "artifact filenames")]
    require(admission.request["binaryPath"] in filenames, "CLI binary missing from artifact filenames")
    canonical(artifact["executable"], regular=True)
    return artifact, finished[0]


def exclusive_json(path: Path, value: object) -> JsonObject:
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        require(stat.S_ISREG(os.fstat(handle.fileno()).st_mode), "output FD is not regular")
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return file_record(path)


def raw_output(path: Path) -> BinaryIO:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        require(stat.S_ISREG(os.fstat(descriptor).st_mode), "raw FD is not regular")
        return os.fdopen(descriptor, "wb")
    except BaseException:
        os.close(descriptor)
        raise


def observation_pins(admission: Admission, root: Path) -> JsonObject:
    validate_rust_tool_launcher(admission.request, "cargo", admission.attempt)
    validate_rust_tool_launcher(admission.request, "rustc", admission.attempt)
    config_paths = [base / name for base in (root, *root.parents)
                    for name in (".cargo/config", ".cargo/config.toml")]
    config_paths += [Path(admission.environment["HOME"]) / ".cargo" / name for name in ("config", "config.toml")]
    require(all(not os.path.lexists(path) for path in config_paths), "Cargo config appeared")
    return {"source": admission.source, "cargo": admission.request["cargo"],
            "rustc": admission.request["rustc"],
            "cargoLauncher": admission.request["cargoLauncher"],
            "rustcLauncher": admission.request["rustcLauncher"],
            "guardCodePins": admission.request["guardCodePins"],
            "capacityAdmission": admission.request["capacityAdmission"],
            "rustupSelectedRustc": admission.request["rustc"],
            "unsupportedCargoConfigsAbsent": [str(path) for path in dict.fromkeys(config_paths)]}

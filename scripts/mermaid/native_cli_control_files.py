from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
import cargo_capacity_guard_native_cli_observation as guard
import produce_html_performance_evidence as owner
from native_guard_inputs import GUARD_CODE
from cargo_capacity_guard import (
    JsonObject,
    _array,
    _text,
)


SCHEMA = "krr-native-cli-managed-build-v3"


CONTROL_MANIFEST_SCHEMA = "krr-native-cli-managed-control-inputs-v1"


CONTROL_MANIFEST_NAME = "scripts/mermaid/native-cli-managed-control-inputs.json"


CONTROL_MANIFEST = Path(__file__).with_name("native-cli-managed-control-inputs.json")


BUILD_RECIPE = "unset OLDPWD; {{CARGO_BUILD}} build -p katana-render-runtime-cli"


def parse_control_manifest(value: object) -> tuple[str, ...]:
    manifest = guard.exact(value, {"schema", "control"}, "managed control inventory")
    guard.require(manifest["schema"] == CONTROL_MANIFEST_SCHEMA,
                  "managed control inventory schema differs")
    values = tuple(_text(item, "managed control path")
                   for item in _array(manifest["control"], "managed control paths"))
    guard.require(len(values) == 192 and len(set(values)) == len(values),
                  "managed control inventory is empty or duplicated")
    for name in values:
        parts = name.split("/")
        guard.require(re.fullmatch(r"[A-Za-z0-9_./-]+", name) is not None
                      and not Path(name).is_absolute()
                      and all(part not in {"", ".", ".."} for part in parts),
                      "managed control path is not canonical relative ASCII")
    guard.require(CONTROL_MANIFEST_NAME in values, "managed control inventory omits itself")
    guard.require(tuple(name for name in values if name.startswith("scripts/build/"))
                  == tuple("scripts/build/" + name for name in GUARD_CODE),
                  "managed capacity guard sources differ")
    return values


CONTROL = parse_control_manifest(guard.parse_json(CONTROL_MANIFEST.read_bytes()))


def current_source(root: Path, query: owner.NativeCliCommandEvidence,
                   untracked: owner.NativeCliCommandEvidence) -> list[JsonObject]:
    names: set[str] = set()
    for result in (query, untracked):
        pin = guard.validate_record(result.observation["stdout"])
        for name in Path(_text(pin["path"], "Git raw")).read_bytes().decode("utf-8").split("\0"):
            if name:
                candidate = root / name
                guard.require(candidate.is_relative_to(root) and not candidate.is_relative_to(root / "tmp")
                              and not candidate.is_relative_to(root / "target"), "Git input outside source")
                names.add(str(guard.canonical(str(candidate), regular=True)))
    return [guard.file_record(Path(name)) for name in sorted(names, key=lambda name: name.encode())]


def admit_source(expected: JsonObject, records: list[JsonObject]) -> None:
    guard.exact(expected, {"schema", "digest", "files"}, "independent expected source")
    guard.require(expected["schema"] == "krr-native-build-source-manifest-v1"
                  and expected["files"] == records and expected["digest"] == guard.source_digest(records),
                  "independent expected source differs from current Git-visible bytes")


def base_environment(protected: list[str]) -> dict[str, str]:
    allowed = guard.ENVIRONMENT_KEYS - {"PWD", "SHLVL", "_", "CARGO", "CARGO_BUILD_JOBS", "TEST_THREADS"} - guard.EMPTY_JUST_ENVIRONMENT_KEYS
    environment = {key: value for key, value in os.environ.items() if key in allowed}
    guard.require(not any(os.environ.get(key) for key in guard.EMPTY_JUST_ENVIRONMENT_KEYS)
                  and os.environ.get("RUSTFLAGS", "-D warnings") == "-D warnings",
                  "nonempty Just selector or different RUSTFLAGS")
    guard.require(bool(environment.get("PATH")) and bool(environment.get("HOME")), "PATH/HOME required")
    environment.update({key: "" for key in guard.EMPTY_JUST_ENVIRONMENT_KEYS})
    environment.update({"RUSTFLAGS": "-D warnings", "SHLVL": "0", "LC_ALL": "C.UTF-8",
                        "LC_CTYPE": "C.UTF-8",
                        "CARGO_CAPACITY_PROTECTED_REFS": json.dumps(protected, separators=(",", ":"))})
    environment.update({"CARGO": " ".join(guard.cargo_proxy_command(environment)),
                        "CARGO_BUILD_JOBS": guard.JUST_DEFAULT_CONCURRENCY,
                        "TEST_THREADS": guard.JUST_DEFAULT_CONCURRENCY})
    guard.require(not environment.get("CARGO_TARGET_DIR"), "alternate Cargo target is unsupported")
    return environment


def guard_environment(base: dict[str, str], root: Path) -> dict[str, str]:
    python = shutil.which("python3", path=base["PATH"])
    guard.require(python is not None and Path(python).is_absolute(), "PATH python3 unavailable")
    return {**base, "PWD": str(root), "_": str(python)}

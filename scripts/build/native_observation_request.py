from __future__ import annotations

import hashlib
from native_guard_inputs import GUARD_CODE
import json
import os
import re
import shutil
import sys
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from cargo_capacity_guard import (
    _array, _integer, _number, _object, _text,
    cargo_configuration_paths, collect_protected_references, load_state,
    validate_build_executable, validate_build_profile, validate_build_selection,
)
from cargo_capacity_guard_state import (
    REFERENCE_STATE_PATH,
)
from native_observation_files import (
    canonical, decimal, environment_digest, environment_record, file_record, policy,
    protected_identity, source_digest, validate_record,
)
from native_observation_format import (
    BUILD_FLAGS, EMPTY_JUST_ENVIRONMENT_KEYS, ENVIRONMENT_KEYS, JUST_DEFAULT_CONCURRENCY,
    REQUEST_ENV, REQUEST_FIELDS, REQUEST_SCHEMA, REQUEST_SHA_ENV, REQUEST_TTL_NS, digest,
    exact, parse_json, require, unique_object,
)
from native_observation_launcher import cargo_proxy_command, validate_rust_tool_launcher
from native_observation_metadata import Admission, request_shapes, validate_metadata


def validate_request(root: Path, command: list[str], environment: Mapping[str, str],
                     *, consumed: bool = False, check_deadline: bool = True) -> Admission:
    require(os.name == "posix", "native managed observation requires POSIX")
    require(REQUEST_ENV in environment and REQUEST_SHA_ENV in environment, "request environment pair is incomplete")
    request_path = canonical(environment[REQUEST_ENV], regular=True)
    attempt = request_path.parent
    require(attempt != root and attempt.is_relative_to(root / "tmp"), "request attempt must be inside repository tmp")
    pin = file_record(request_path)
    require(pin["sha256"] == digest(environment[REQUEST_SHA_ENV]), "request SHA256 differs")
    request = exact(parse_json(request_path.read_bytes()), REQUEST_FIELDS, "native request")
    require(request["schema"] == REQUEST_SCHEMA, "native request schema differs")
    request_shapes(request)
    nonce = digest(request["attemptToken"])
    require(attempt.name == nonce, "attempt directory differs from nonce")
    require(not os.path.lexists(attempt / "observation.json")
            and (consumed or not os.path.lexists(attempt / "started.json")), "attempt already consumed")
    if not consumed:
        require(all(not os.path.lexists(attempt / name) for name in
                    ("cargo.stdout.raw", "cargo.stderr.raw", "capacity.before.json", "capacity.after.json")),
                "attempt contains stale observation outputs")
    issued = decimal(request["issuedMonotonicNs"], "request issue")
    expires = decimal(request["expiresMonotonicNs"], "request expiry")
    require(expires == issued + REQUEST_TTL_NS and issued <= time.monotonic_ns()
            and (not check_deadline or time.monotonic_ns() < expires), "request deadline invalid")
    for key, expected in (("cwd", root), ("target", root / "target"), ("binaryPath", root / "target/debug/krr")):
        require(request[key] == str(expected), key + " differs")
        canonical(request[key])
    cargo = validate_record(request["cargo"])
    validate_record(request["rustc"])
    validate_rust_tool_launcher(request, "cargo", attempt)
    validate_rust_tool_launcher(request, "rustc", attempt)
    require(command == [*cargo_proxy_command(environment), *BUILD_FLAGS],
            "only exact Justfile RTK-proxy Cargo build is admitted")
    validate_build_profile("debug", command)
    validate_build_selection(root, environment)
    validate_build_executable(root, command, environment)
    require(not cargo_configuration_paths(root, environment), "native observation does not admit Cargo configs")
    child_environment = {key: value for key, value in environment.items() if key not in (REQUEST_ENV, REQUEST_SHA_ENV)}
    require(all(child_environment.get(key, "") == "" for key in EMPTY_JUST_ENVIRONMENT_KEYS),
            "Just receipt/raster selectors must be empty for native build")
    unknown = sorted(set(child_environment) - ENVIRONMENT_KEYS)
    require(not unknown, "unsupported Cargo environment keys: " + ", ".join(unknown))
    require(bool(child_environment.get("PATH")) and bool(child_environment.get("HOME"))
            and child_environment.get("RUSTFLAGS") == "-D warnings", "unsupported Cargo environment")
    require(child_environment.get("CARGO") == " ".join(cargo_proxy_command(child_environment)),
            "Just Cargo export differs from the admitted proxy")
    for key in ("CARGO_BUILD_JOBS", "TEST_THREADS"):
        require(child_environment.get(key) == JUST_DEFAULT_CONCURRENCY,
                "Just concurrency export differs: " + key)
    if "PWD" in child_environment:
        require(child_environment["PWD"] == str(root), "Just PWD differs from repository")
    if "SHLVL" in child_environment:
        require(child_environment["SHLVL"] == "0", "Just SHLVL must preserve managed base zero")
    if "_" in child_environment:
        python = shutil.which("python3", path=child_environment["PATH"])
        require(python is not None and Path(python).is_absolute() and child_environment["_"] == python,
                "Just underscore differs from PATH python3 invocation")
    if "__CF_USER_TEXT_ENCODING" in child_environment:
        encoding = child_environment["__CF_USER_TEXT_ENCODING"]
        require(sys.platform == "darwin" and re.fullmatch(r"0x[0-9A-Fa-f]+:0x[0-9A-Fa-f]+:0x[0-9A-Fa-f]+", encoding) is not None,
                "CoreFoundation environment is not a Darwin uid record")
        require(int(encoding.split(":")[0], 16) == os.getuid(), "CoreFoundation environment uid differs")
    require(environment_record(request["environment"]) == child_environment
            and request["environmentSha256"] == environment_digest(child_environment), "Cargo environment differs")
    source_pin = validate_record(request["sourceManifest"])
    require(Path(_text(source_pin["path"], "source manifest path")).parent == attempt, "source manifest outside attempt")
    manifest = exact(parse_json(Path(_text(source_pin["path"], "source manifest path")).read_bytes()),
                     {"schema", "digest", "files"}, "source manifest")
    require(manifest["schema"] == "krr-native-build-source-manifest-v1", "source manifest schema differs")
    records = [validate_record(item) for item in _array(manifest["files"], "source files")]
    paths = [_text(row["path"], "source path") for row in records]
    require(paths == sorted(set(paths), key=lambda item: item.encode("utf-8")), "source paths not unique sorted")
    require(all(Path(path).is_relative_to(root) and not Path(path).is_relative_to(root / "target")
                and not Path(path).is_relative_to(root / "tmp") for path in paths), "source contains generated/outside path")
    require(manifest["digest"] == request["sourceDigest"] == source_digest(records), "source digest differs")
    visible: set[str] = set()
    for flags in (["ls-files", "-z"], ["ls-files", "--others", "--exclude-standard", "-z"]):
        query = subprocess.run(["git", *flags], cwd=root, capture_output=True, timeout=30, check=False)
        require(query.returncode == 0, "Git source inventory unavailable")
        visible.update(str(root / item.decode("utf-8")) for item in query.stdout.split(b"\0") if item)
    require(set(paths) == visible, "source manifest differs from current Git source set")
    required = {str(root / suffix) for suffix in ("Cargo.toml", "Cargo.lock", "Justfile",
                "crates/katana-render-runtime-cli/Cargo.toml", "crates/katana-render-runtime-cli/src/main.rs")}
    code_paths = [root / "scripts/build" / name for name in GUARD_CODE]
    code = [validate_record(item) for item in _array(request["guardCodePins"], "guard code pins")]
    require([row["path"] for row in code] == [str(path) for path in code_paths], "guard code pin roles differ")
    require(required.union(str(path) for path in code_paths).issubset(paths)
            and all(row in records for row in code), "required source/code missing")
    expected_features = validate_metadata(request, root, attempt)
    admission = exact(request["capacityAdmission"], {"state", "protectedRegistry", "refs", "capacityPolicy",
                      "environmentValue", "environmentSha256"}, "capacity admission")
    state_path = root / REFERENCE_STATE_PATH
    state = validate_record(admission["state"], expected=state_path)
    registry = validate_record(admission["protectedRegistry"])
    registry_path = Path(_text(registry["path"], "registry path"))
    require(registry_path.is_relative_to(root / "tmp") and not registry_path.is_relative_to(attempt),
            "registry must be a current independent capacity input")
    refs = [protected_identity(item) for item in _array(admission["refs"], "protected refs")]
    registry_value = exact(parse_json(registry_path.read_bytes()), {"schema", "physicalRefCount", "refs"}, "protected registry")
    require(registry_value["schema"] == "krr-protected-refs-successor-v1"
            and _integer(registry_value["physicalRefCount"], "protected count") == len(refs) > 0
            and registry_value["refs"] == refs, "current protected registry differs")
    protected = [_text(row["path"], "protected path") for row in refs]
    require(len(set(protected)) == len(protected), "protected paths not unique")
    env_value = child_environment.get("CARGO_CAPACITY_PROTECTED_REFS")
    require(env_value is not None and admission["environmentValue"] == env_value
            and admission["environmentSha256"] == hashlib.sha256(env_value.encode()).hexdigest(), "protected environment differs")
    require(_array(json.loads(_text(env_value, "protected environment"), object_pairs_hook=unique_object), "protected environment") == protected
            and collect_protected_references([], env_value) == protected, "protected environment paths differ")
    fixed_policy = exact(admission["capacityPolicy"], set(policy(root / "target")), "capacity policy")
    for name, wanted in policy(root / "target").items():
        if isinstance(wanted, int):
            require(_number(fixed_policy[name], "capacity policy " + name) == wanted, "fixed capacity policy differs")
        else:
            require(fixed_policy[name] == wanted, "fixed capacity policy differs")
    state_sha = digest(state["sha256"])
    saved = load_state(state_path, state_sha)
    for key, policy_value in policy(root / "target").items():
        if key != "threshold_bytes":
            require(saved.get(key) == policy_value and not isinstance(saved.get(key), bool), "fixed capacity state differs")
    metadata_process = parse_json(Path(_text(_object(request["metadataObservation"], "metadata observation")["path"],
                                                 "metadata observation path")).read_bytes())
    roles = [pin, source_pin, _object(request["metadata"], "metadata"),
             _object(request["metadataObservation"], "metadata observation"),
             _object(metadata_process["stderr"], "metadata stderr"), cargo, state, registry]
    reserved_outputs = {attempt / name for name in ("started.json", "observation.json", "cargo.stdout.raw",
                        "cargo.stderr.raw", "capacity.before.json", "capacity.after.json")}
    require(all(Path(_text(row["path"], "role path")) not in reserved_outputs for row in roles),
            "input aliases reserved output role")
    role_ids = [(Path(_text(row["path"], "role path")).stat().st_dev,
                 Path(_text(row["path"], "role path")).stat().st_ino) for row in roles]
    require(len(set(role_ids)) == len(role_ids), "input roles alias inodes")
    return Admission(request, pin, attempt, child_environment, records, protected,
                     state_path, state_sha, expected_features)

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import cargo_capacity_guard as guard
from cargo_capacity_guard_active_profile_fixture_helpers import (
    CALLS as CALLS, CleanupReport as CleanupReport, CompilerMessage as CompilerMessage,
    FileIdentity as FileIdentity, FixtureState as FixtureState, GuardReport as GuardReport,
    WorkspaceMetadata as WorkspaceMetadata, capacity_report as capacity_report,
    cargo_messages as cargo_messages, fixture_state as fixture_state,
    workspace_metadata as workspace_metadata,
)


def allocated_bytes(value: object) -> int:
    if value is None:
        raise AssertionError("actual allocated-byte metric is required")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise AssertionError("actual allocated-byte metric must be a non-negative integer")
    return value


def size_bytes(target: Path) -> int:
    return allocated_bytes(guard.size_bytes(target))


def cargo_env(target: Path, build: Path | None = None) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("CARGO_") and key not in {"RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"}}
    env.update(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="2")
    env["CARGO_BUILD_BUILD_DIR"] = str(build if build is not None else target)
    env.update(RUSTFLAGS="", RUSTC_WRAPPER="", RUSTC_WORKSPACE_WRAPPER="")
    return env


def real_cargo(root: Path, args: Sequence[str], env: dict[str, str]) -> str:
    cargo = shutil.which("cargo")
    if cargo is None:
        raise AssertionError("real Cargo is required")
    env = {**env, "CARGO_INCREMENTAL": "0" if "--release" in args else "1"}
    completed = subprocess.run([cargo, *args, "--manifest-path", str(root / "Cargo.toml")],
                               cwd=root, env=env, text=True, capture_output=True, timeout=60)
    log_cargo(root, args, env, completed)
    if completed.returncode:
        raise AssertionError(completed.stderr)
    return completed.stdout


def log_cargo(root: Path, args: Sequence[str], env: dict[str, str],
              completed: subprocess.CompletedProcess[str]) -> None:
    destination = os.environ.get("CAPACITY_FIXTURE_LOG_DIR")
    if destination is None:
        return
    base = Path(destination) / str(next(CALLS))
    base.with_suffix(".stdout").write_text(completed.stdout)
    base.with_suffix(".stderr").write_text(completed.stderr)
    inputs = [root / "Cargo.lock", *root.rglob("*.toml"), *root.rglob("*.rs")]
    record = {"root": str(root), "args": args, "exit": completed.returncode,
              "env": {key: env[key] for key in ("CARGO_TARGET_DIR", "CARGO_BUILD_BUILD_DIR", "CARGO_BUILD_JOBS") if key in env},
              "sourcePins": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}}
    base.with_suffix(".json").write_text(json.dumps(record, sort_keys=True) + "\n")


def create_workspace(root: Path) -> None:
    (root / "Cargo.toml").write_text('[workspace]\nmembers=["helper","consumer"]\nresolver="2"\n')
    for name in ("helper", "consumer"):
        member = root / name
        (member / "src").mkdir(parents=True)
        content = f'[package]\nname="{name}"\nversion="0.1.0"\nedition="2021"\n'
        if name == "consumer":
            content += '[dependencies]\nhelper={path="../helper"}\n'
        (member / "Cargo.toml").write_text(content)
        body = 'pub fn inc(a: u64) -> u64 { a + 1 }\n'
        if name == "consumer":
            body = 'pub fn sum(a: u64) -> u64 { helper::inc(a) }\n'
        (member / "src/lib.rs").write_text(body)


def fixture(root: Path) -> tuple[Path, Path, list[Path], int, list[str], WorkspaceMetadata]:
    create_workspace(root)
    target = root / "target"
    scope = target / "active"
    real_cargo(root, ["build", "--release", "--offline"], cargo_env(scope, scope / "build"))
    baseline = size_bytes(target)
    inactive = target / "inactive/debug"
    real_cargo(root, ["build", "--offline"], cargo_env(inactive.parent))
    meta = workspace_metadata(json.loads(real_cargo(
        root, ["metadata", "--no-deps", "--locked", "--format-version", "1"], cargo_env(target))))
    prefixes = guard.workspace_incremental_prefixes(root, meta)
    active = [scope / "release", scope / "build/release"]
    return target, inactive, active, baseline, prefixes, meta


def identities(paths: Sequence[Path]) -> list[FileIdentity]:
    return [(str(path), path.stat().st_dev, path.stat().st_ino, path.stat().st_size,
             hashlib.sha256(path.read_bytes()).hexdigest()) for path in sorted(paths)]


def active_files(profiles: Sequence[Path]) -> list[Path]:
    return [path for profile in profiles for path in profile.rglob("*")
            if path.is_file() and path.name not in {".cargo-lock", ".cargo-build-lock", ".cargo-artifact-lock"}]


def protect_outputs(root: Path, profiles: Sequence[Path]) -> list[Path]:
    outputs = [path for profile in profiles for path in (profile / "deps").glob("*.rlib")]
    if not outputs:
        raise AssertionError("actual Cargo libraries are required")
    consumers = root / "frozen-consumers"
    consumers.mkdir()
    paths = []
    for index in range(15):
        path = consumers / str(index)
        os.link(outputs[index % len(outputs)], path)
        paths.append(path)
    return paths


def guard_call(root: Path, target: Path, retained: Sequence[Path], refs: Sequence[Path],
               baseline: int, sentinel: Path) -> tuple[int, GuardReport, FixtureState]:
    state = root / "state.json"
    state.write_text(json.dumps({"baseline_bytes": baseline, "target": str(target), "factor": 2,
                                 "metric": guard.CAPACITY_METRIC, "metric_version": guard.CAPACITY_METRIC_VERSION}))
    env = cargo_env(target)
    env.update(CARGO_CAPACITY_GUARD_ROOT=str(root), CARGO_CAPACITY_PROTECTED_REFS=json.dumps(list(map(str, refs))))
    options = [part for ref in refs for part in ("--protected-ref", str(ref))]
    options += [part for profile in retained for part in ("--retain-profile", str(profile))]
    child = [sys.executable, "-B", "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).touch()", str(sentinel)]
    completed = subprocess.run([sys.executable, "-B", guard.__file__, "--state", str(state), "--factor", "2",
                                "--print-json", *options, "--", *child], cwd=root, env=env,
                               text=True, capture_output=True, timeout=60)
    return (completed.returncode, capacity_report(json.loads(completed.stdout)),
            fixture_state(json.loads(state.read_text())))

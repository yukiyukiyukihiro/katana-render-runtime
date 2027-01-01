"""管理済みCLI buildの固定入力と既存ownerへの束縛。"""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
import cargo_capacity_guard_native_cli_observation as guard
import produce_html_performance_evidence as owner
import verify_html_performance_evidence as gate
from cargo_capacity_guard import (
    JsonObject,
    _array,
    _object,
    _text,
    cargo_configuration_paths,
    load_state,
)
from cargo_capacity_guard_state import REFERENCE_STATE_PATH
from native_cli_control_files import current_source
from native_cli_control_files import (
    CONTROL as CONTROL,
    CONTROL_MANIFEST_NAME as CONTROL_MANIFEST_NAME,
    admit_source as admit_source,
    base_environment as base_environment,
    guard_environment as guard_environment,
    parse_control_manifest as parse_control_manifest,
)
from native_cli_just import _just_launcher, _query_just
from native_cli_just import validate_just as validate_just


@dataclass(frozen=True)
class Bindings:
    root: Path
    attempt: Path
    tools: dict[str, JsonObject]
    tool_launchers: dict[str, JsonObject]
    environment: dict[str, str]
    child_environment: dict[str, str]
    capacity: JsonObject
    expected: JsonObject
    just_resolution_queries: list[JsonObject]

    def run(self, argv: list[str], role: owner.MeasurementRole, label: str,
            *, environment: dict[str, str] | None = None) -> owner.NativeCliCommandEvidence:
        return owner.observe_native_cli_command(argv, role=role, cwd=self.root,
            env=self.child_environment if environment is None else environment,
            log_directory=self.attempt / "lifecycle", attempt_token=self.attempt.name, label=label)

    def source(self) -> list[JsonObject]:
        git = _text(self.tools["git"]["path"], "Git path")
        return current_source(self.root,
            self.run([git, "ls-files", "-z"], "tool-query", "probe-1-source"),
            self.run([git, "ls-files", "--others", "--exclude-standard", "-z"],
                     "tool-query", "probe-2-source"))

    def snapshot(self) -> JsonObject:
        source = self.source()
        admit_source(self.expected, source)
        tool_launchers = self.resolve_tool_launchers()
        source_paths = {_text(row["path"], "source path") for row in source}
        guard.require(all(str(self.root / name) in source_paths for name in CONTROL), "managed code absent from source")
        configs = cargo_configuration_paths(self.root, self.child_environment)
        guard.require(not configs, "Cargo configurations unsupported")
        toolchains = [base / name for base in (self.root, *self.root.parents)
                      for name in ("rust-toolchain", "rust-toolchain.toml")]
        return {"source": source, "tools": {key: guard.file_record(Path(_text(pin["path"], key)))
                                            for key, pin in self.tools.items()},
                "toolLaunchers": tool_launchers,
                "control": [guard.file_record(self.root / name) for name in CONTROL],
                "environment": self.child_environment,
                "environmentSha256": guard.environment_digest(self.child_environment),
                "capacityAdmission": capacity_admission(self.root, Path(_text(
                    _object(self.capacity["protectedRegistry"], "registry")["path"], "registry path"))),
                "toolchainFiles": [guard.file_record(path) for path in toolchains if path.exists()],
                "toolchainAbsent": [str(path) for path in toolchains if not path.exists()]}

    def resolve_tool_launchers(self) -> dict[str, JsonObject]:
        resolved: dict[str, JsonObject] = {"just": _just_launcher(self.child_environment)}
        guard.require(resolved["just"] == self.tool_launchers["just"], "Just launcher identity changed")
        just = _query_just(self.root, self.attempt, self.child_environment,
                           _text(self.tools["rtk"]["path"], "RTK path"), resolved["just"],
                           self.just_resolution_queries)
        guard.require(just == self.tools["just"] and _just_launcher(self.child_environment) == resolved["just"],
                      "Just executable or launcher identity changed")
        for name in ("cargo", "rustc"):
            tool = gate.resolve_rust_tool(
                self.root, name, self.child_environment, cwd=self.root)
            executable = Path(_text(self.tools[name]["path"], name))
            guard.require(tool.executable == executable, name + " Rustup resolution changed")
            guard.require(tool.dispatcher.name == "rustup", name + " Rustup launcher is required")
            resolved[name] = gate.rust_tool_launcher_pin(tool)
        guard.require(resolved == self.tool_launchers, "tool launcher identity changed")
        return resolved


def capacity_admission(root: Path, registry_path: Path) -> JsonObject:
    state_path = root / REFERENCE_STATE_PATH
    state = guard.file_record(state_path)
    saved = load_state(state_path, _text(state["sha256"], "state SHA"))
    for key, expected in guard.policy(root / "target").items():
        if key != "threshold_bytes":
            guard.require(saved.get(key) == expected and not isinstance(saved.get(key), bool),
                          "fixed saved capacity state differs: " + key)
    value = guard.exact(guard.parse_json(registry_path.read_bytes()),
                        {"schema", "physicalRefCount", "refs"}, "protected registry")
    refs = [guard.protected_identity(row) for row in _array(value["refs"], "protected refs")]
    guard.require(value["schema"] == "krr-protected-refs-successor-v1"
                  and value["physicalRefCount"] == len(refs) > 0, "protected registry count differs")
    paths = [_text(row["path"], "protected path") for row in refs]
    guard.require(len(paths) == len(set(paths)), "protected paths not unique")
    encoded = json.dumps(paths, separators=(",", ":"))
    return {"state": state,
            "protectedRegistry": guard.file_record(registry_path), "refs": refs,
            "capacityPolicy": guard.policy(root / "target"), "environmentValue": encoded,
            "environmentSha256": hashlib.sha256(encoded.encode()).hexdigest()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="既存guardで固定容量stateと保護refを検証する")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--protected-registry", required=True)
    args = parser.parse_args(argv)
    root = guard.canonical(args.repo)
    registry = guard.canonical(args.protected_registry, regular=True)
    guard.require(root.is_dir(), "repo path is not a directory")
    json.dump(capacity_admission(root, registry), sys.stdout, separators=(",", ":"), ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


def construct_bindings(root: Path, attempt: Path, expected_path: Path, expected_sha: str,
                       registry_path: Path, registry_sha: str, cargo: Path, rustc: Path) -> Bindings:
    guard.canonical(str(root))
    guard.canonical(str(attempt))
    guard.require(expected_path.is_relative_to(root / "tmp") and registry_path.is_relative_to(root / "tmp")
                  and not registry_path.is_relative_to(attempt), "independent admission outside repository tmp")
    guard.require(shlex.quote(str(cargo)) == str(cargo), "Cargo path requires unsupported Just shell quoting")
    guard.require(attempt.is_relative_to(root / "tmp") and attempt.name == guard.digest(attempt.name),
                  "attempt path differs")
    expected_pin = guard.file_record(expected_path)
    guard.require(expected_pin["sha256"] == guard.digest(expected_sha)
                  and not expected_path.is_relative_to(attempt), "independent source pin differs")
    expected = guard.parse_json(expected_path.read_bytes())
    guard.require(guard.file_record(registry_path)["sha256"] == guard.digest(registry_sha),
                  "independently approved protected registry SHA differs")
    capacity = capacity_admission(root, registry_path)
    protected = [_text(row["path"], "protected path") for row in _array(capacity["refs"], "refs")
                 if isinstance(row, dict)]
    environment = base_environment(protected)
    cargo_tool = gate.resolve_rust_tool(root, "cargo", environment, cwd=root)
    rustc_tool = gate.resolve_rust_tool(root, "rustc", environment, cwd=root)
    guard.require(cargo_tool.executable == cargo and rustc_tool.executable == rustc,
                  "selected Cargo/Rustc executable differs from Rustup resolution")
    guard.require(cargo_tool.dispatcher.name == rustc_tool.dispatcher.name == "rustup",
                  "Rustup launchers are required")
    guard.require(cargo_tool.executable.parent == rustc_tool.executable.parent,
                  "Cargo/rustc must be one selected toolchain directory")
    paths = {"cargo": cargo, "rustc": rustc}
    paths["lsof"] = owner.native_raw_fd_observer_path()
    for name in ("rtk", "python3", "git", "bash", "bun"):
        resolved = shutil.which(name, path=environment["PATH"])
        guard.require(resolved is not None, "required tool unavailable: " + name)
        paths[name] = Path(str(resolved)).resolve(strict=True)
    validate_just(root)
    just_launcher = _just_launcher(environment)
    child_environment = guard_environment(environment, root)
    queries: list[JsonObject] = []
    native_just = _query_just(root, attempt, child_environment, str(paths["rtk"]), just_launcher, queries)
    guard.require(_just_launcher(environment) == just_launcher, "Just launcher changed during admission")
    paths["just"] = Path(_text(native_just["path"], "Just executable"))
    tools = {name: guard.file_record(path) for name, path in paths.items()}
    guard.require(tools["just"] == native_just, "Just executable changed during admission")
    guard.require(all(path.stat().st_mode & 0o111 for path in paths.values())
                  and cargo.name == "cargo" and rustc.name == "rustc", "tool executable/name differs")
    tool_launchers = {name: gate.rust_tool_launcher_pin(tool)
                      for name, tool in (("cargo", cargo_tool), ("rustc", rustc_tool))}
    tool_launchers["just"] = just_launcher
    return Bindings(root, attempt, tools, tool_launchers, environment,
                    child_environment, capacity, expected, queries)

from __future__ import annotations

import re
import shutil
from pathlib import Path
import cargo_capacity_guard_native_cli_observation as guard
import produce_html_performance_evidence as owner
from cargo_capacity_guard import (
    JsonObject,
    _array,
    _text,
)
from native_cli_control_files import BUILD_RECIPE


def _just_launcher(environment: dict[str, str]) -> JsonObject:
    selected = shutil.which("just", path=environment["PATH"])
    if selected is None:
        raise RuntimeError("required tool unavailable: just")
    launcher = Path(selected)
    guard.require(launcher.is_absolute() and launcher.name == "just",
                  "Just launcher path differs")
    target = launcher.resolve(strict=True)
    pin = guard.file_record(target)
    guard.require(bool(target.stat().st_mode & 0o111), "Just target is not executable")
    return {"path": str(launcher), "resolvedPath": str(target), "sha256": pin["sha256"],
            "resolutionArgv": [str(launcher), "--evaluate", "NATIVE_JUST_EXECUTABLE"]}


def _query_just(root: Path, attempt: Path, environment: dict[str, str], rtk: str,
                launcher: JsonObject, queries: list[JsonObject]) -> JsonObject:
    argv = [_text(item, "Just resolution argv")
            for item in _array(launcher["resolutionArgv"], "Just resolution argv")]
    result = owner.observe_native_cli_command([rtk, "proxy", *argv], role="tool-query",
        cwd=root, env=environment, log_directory=attempt / "lifecycle",
        attempt_token=attempt.name, label="probe-just-resolution")
    queries.append({"observation": result.observation, "lifecycle": result.lifecycle})
    output = guard.validate_record(result.observation["stdout"])
    lines = Path(_text(output["path"], "Just resolution output")).read_bytes().decode("utf-8").splitlines()
    guard.require(len(lines) == 1, "Just resolution output differs")
    selected = Path(lines[0])
    guard.require(selected.is_absolute() and str(selected) == lines[0] and ".." not in selected.parts,
                  "Just executable path differs")
    executable = selected.resolve(strict=True)
    pin = guard.file_record(executable)
    guard.require(bool(executable.stat().st_mode & 0o111), "Just executable is not executable")
    return pin


def validate_just(root: Path) -> None:
    text = (root / "Justfile").read_text()
    required = ['set shell := ["bash", "-uc"]',
                'NATIVE_JUST_EXECUTABLE := just_executable()',
                'export CARGO := env_var_or_default("CARGO", RTK_PROXY_CMD + "cargo")',
                'JOBS := env_var_or_default("JOBS", "2")',
                'export CARGO_BUILD_JOBS := JOBS',
                'export TEST_THREADS := env_var_or_default("TEST_THREADS", "2")',
                'CARGO_BUILD := "python3 " + quote(REPO_ROOT + "/scripts/build/cargo_capacity_guard.py") + " --retain-build-profile debug -- " + CARGO',
                'export RUSTFLAGS := env_var_or_default("RUSTFLAGS", "-D warnings")',
                'rust-facts-host-prebuild:\n    bun scripts/runtime-bundles/runtime-rust-facts-host.ts prepare {{quote(REPO_ROOT)}} {{quote(REPO_ROOT + "/tmp/quality/rust-facts-host/current/receipt.json")}}\n',
                f"krr-build:\n    {BUILD_RECIPE}\n",
                'protected-capacity-admission protected_registry:\n'
                '    python3 scripts/mermaid/native_cli_build_bindings.py --repo {{quote(REPO_ROOT)}} '
                '--protected-registry {{quote(protected_registry)}}\n']
    required += [f'export {key} := env_var_or_default("{key}", "")'
                 for key in guard.EMPTY_JUST_ENVIRONMENT_KEYS]
    guard.require(all(text.count(line) == 1 for line in required), "fixed Just route differs")
    guard.require(len(re.findall(r"(?m)^\s*NATIVE_JUST_EXECUTABLE\s*[:+?]?=", text)) == 1,
                  "fixed Just executable declaration differs")
    host_prebuild = re.search(r"^rust-facts-host-prebuild:\n((?:[ \t]+.*\n|\n)*)", text, re.MULTILINE)
    guard.require(host_prebuild is not None and host_prebuild[1].strip()
                  == 'bun scripts/runtime-bundles/runtime-rust-facts-host.ts prepare {{quote(REPO_ROOT)}} '
                     '{{quote(REPO_ROOT + "/tmp/quality/rust-facts-host/current/receipt.json")}}',
                  "fixed Rust facts host prebuild route differs")
    recipe = re.search(r"^krr-build:\n((?:[ \t]+.*\n|\n)*)", text, re.MULTILINE)
    guard.require(recipe is not None and recipe[1].strip()
                  == BUILD_RECIPE, "extra Just build command")
    admission = re.search(r"^protected-capacity-admission protected_registry:\n((?:[ \t]+.*\n|\n)*)",
                          text, re.MULTILINE)
    guard.require(admission is not None and admission[1].strip()
                  == "python3 scripts/mermaid/native_cli_build_bindings.py --repo {{quote(REPO_ROOT)}} "
                     "--protected-registry {{quote(protected_registry)}}",
                  "protected capacity admission Just route differs")

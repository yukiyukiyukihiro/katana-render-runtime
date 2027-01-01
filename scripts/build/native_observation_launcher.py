from __future__ import annotations

import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from cargo_capacity_guard import (
    JsonObject, _object, _text,
)
from native_observation_files import canonical, environment_record, validate_record
from native_observation_format import RUSTUP_QUERY_ATTEMPT, RUSTUP_QUERY_EVIDENCE, exact, require


def cargo_proxy_command(environment: Mapping[str, str]) -> list[str]:
    rtk = shutil.which("rtk", path=environment.get("PATH"))
    if rtk is None or not Path(rtk).is_absolute():
        raise RuntimeError("Justfile RTK proxy is unavailable")
    return [rtk, "proxy", "cargo"]


def validate_rust_tool_launcher(request: JsonObject, name: str, attempt: Path) -> None:
    import produce_html_performance_evidence as native_owner
    import verify_html_performance_evidence as rust_tools

    global RUSTUP_QUERY_ATTEMPT
    environment = environment_record(request["environment"])
    executable_pin = validate_record(request[name])
    launcher = exact(request[name + "Launcher"],
                     {"path", "resolvedPath", "sha256", "resolutionArgv"}, name + " launcher")
    root = canonical(request["cwd"])
    if RUSTUP_QUERY_ATTEMPT != attempt:
        RUSTUP_QUERY_EVIDENCE.clear()
        RUSTUP_QUERY_ATTEMPT = attempt

    def query(argv: Sequence[str], cwd: Path, environment: Mapping[str, str]) -> str:
        evidence = native_owner.observe_native_cli_command(
            argv, role="tool-query", log_directory=attempt / "lifecycle", cwd=cwd,
            env=environment, attempt_token=attempt.name, label="probe-rustup-" + name)
        RUSTUP_QUERY_EVIDENCE.append({"observation": evidence.observation, "lifecycle": evidence.lifecycle})
        stdout = _object(evidence.observation["stdout"], name + " Rustup stdout")
        return Path(_text(stdout["path"], name + " Rustup stdout path")).read_text(encoding="utf-8")

    try:
        tool = rust_tools.resolve_rust_tool(root, name, environment, cwd=root, query=query)
    except (OSError, RuntimeError, ValueError) as error:
        raise RuntimeError(name + " Rustup resolution failed") from error
    proof: JsonObject = {name + "Launcher": launcher, name + "Executable": executable_pin}
    try:
        rust_tools.validate_rust_tool_pin(proof, name, tool)
    except (OSError, ValueError) as error:
        raise RuntimeError(name + " Rustup tool pin differs") from error
    require(tool.dispatcher.name == "rustup", name + " Rustup launcher is required")
